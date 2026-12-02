import json
from datetime import datetime, timezone

import pytest
from sqlmodel import Session

from smart_price_tag.catalog import (CatalogError, description_with_unit, format_brasilia_input,
                                     product_description, remove_promotion, save_product, save_promotion)
from smart_price_tag.db import Product, Tag, create_tables, make_engine
from smart_price_tag.publisher import content_for_tag, stage_configs
from smart_price_tag.security import sign_data


def test_promotion_brasilia_conversion_and_future_boundary(tmp_path):
    engine = make_engine(tmp_path / "catalog.db")
    create_tables(engine)
    with Session(engine) as session:
        product = save_product(session, product_id=None, name="Produto teste", price="999,99", description="Teste", ean13="7891234567895")
        now = datetime(2026, 11, 11, 23, 59, tzinfo=timezone.utc)
        save_promotion(session, product.id, "0,01", "2026-11-11T21:00", now=now)
        expected = int(datetime(2026, 11, 12, 0, 0, tzinfo=timezone.utc).timestamp())
        assert product.promotion_price_cents == 1
        assert product.promotion_ends_at == expected
        assert format_brasilia_input(expected) == "2026-11-11T21:00"
        for price, ends_at in [("0,01", "2026-11-11T20:59"), ("1000,00", "2026-11-12T21:00"), ("1,00", "2026-02-30T12:00")]:
            with pytest.raises(CatalogError):
                save_promotion(session, product.id, price, ends_at, now=now)
        assert product.promotion_ends_at == expected


@pytest.mark.parametrize(('cents', 'quantity', 'expected'), [
    (2000, '2.5', '8,00'), (1, '2', '0,01'), (100, '8', '0,13'),
    (99999, '0.000001', '999990000,00'), (2000, '2500', '0,01'),
])
def test_unit_price_decimal_rounding(cents, quantity, expected):
    assert description_with_unit('Teste', cents, 'L', quantity) == f'{expected} R$/L Teste'


def test_milk_unit_description_uses_only_space_as_separator():
    description = description_with_unit('Leite Integral', 850, 'L', '2.5')
    assert description == '3,40 R$/L Leite Integral'
    assert len(description) == 24


def test_unit_descriptions_follow_edit_promotion_and_removal(tmp_path):
    engine = make_engine(tmp_path / 'unit.db')
    create_tables(engine)
    with Session(engine) as session:
        values = dict(name='Suco', price='20,00', description='Uva', ean13='7891234567895',
                      indicate_unit='on', measure_unit='L', measure_quantity='2,500')
        product = save_product(session, product_id=None, **values)
        assert product.measure_quantity == '2.5'
        assert product.description == 'Uva'
        assert product_description(product) == '8,00 R$/L Uva'
        tag = Tag(identifier='A1B2C3D4E5F6', product_id=product.id)
        session.add(tag)
        session.commit()
        save_promotion(session, product.id, '15,00', '2099-01-01T12:00')
        body = content_for_tag(session, tag)
        assert body['produto']['descricao'] == '8,00 R$/L Uva'
        assert body['promocao']['descricao'] == '6,00 R$/L Uva'
        assert body['promocao']['preco'] == 1500
        master = bytes(range(32))
        assert stage_configs(session, master, reason='promocao') == 1
        envelope = json.loads(tag.pending_payload)
        assert envelope['hmac'] == sign_data(master, tag.identifier, envelope['dados'])
        assert json.loads(envelope['dados'])['promocao']['descricao'] == '6,00 R$/L Uva'
        sequence = tag.sequence
        assert stage_configs(session, master) == 0
        assert tag.sequence == sequence
        save_promotion(session, product.id, '10,00', '2099-01-01T12:00')
        assert content_for_tag(session, tag)['promocao']['descricao'] == '4,00 R$/L Uva'
        save_product(session, product_id=product.id, **{**values, 'price': '25,00', 'measure_quantity': '5'})
        body = content_for_tag(session, tag)
        assert body['produto']['descricao'] == '5,00 R$/L Uva'
        assert body['promocao']['descricao'] == '2,00 R$/L Uva'
        remove_promotion(session, product.id)
        assert content_for_tag(session, tag)['promocao'] is None
        assert content_for_tag(session, tag)['produto']['descricao'] == '5,00 R$/L Uva'
        save_product(session, product_id=product.id, **{**values, 'indicate_unit': ''})
        assert product.measure_unit is None and product.measure_quantity is None
        assert product_description(product) == 'Uva'
        save_promotion(session, product.id, '10,00', '2099-01-01T12:00')
        assert set(content_for_tag(session, tag)['promocao']) == {'preco', 'expira_em'}


@pytest.mark.parametrize('quantity', ['', '0', '-1', 'NaN', 'Infinity', '1e2', '1/2', '0,0000001', '1000000000', '1,2.3'])
def test_invalid_unit_quantities_are_rejected(tmp_path, quantity):
    engine = make_engine(tmp_path / 'invalid.db')
    create_tables(engine)
    with Session(engine) as session, pytest.raises(CatalogError):
        save_product(session, product_id=None, name='Teste', price='20,00', description='Teste',
                     ean13='7891234567895', indicate_unit='on', measure_unit='L', measure_quantity=quantity)


def test_unit_description_budget_and_invalid_unit(tmp_path):
    engine = make_engine(tmp_path / 'limit.db')
    create_tables(engine)
    values = dict(name='Teste', price='20,00', description='D' * 20, ean13='7891234567895',
                  indicate_unit='on', measure_unit='L', measure_quantity='2,5')
    with Session(engine) as session:
        product = save_product(session, product_id=None, **values)
        assert len(product_description(product)) == 30
        for changes in ({'description': 'D' * 21}, {'price': '200,00'}, {'measure_unit': 'inválida'}):
            with pytest.raises(CatalogError):
                save_product(session, product_id=product.id, **{**values, **changes})
        session.expire_all()
        assert product.price_cents == 2000
        assert product.description == 'D' * 20


def test_promotion_preserves_legacy_description_without_unit_pricing(tmp_path):
    engine = make_engine(tmp_path / 'legacy.db')
    create_tables(engine)
    create_tables(engine)  # Startup migrations are safe to run again.
    with Session(engine) as session:
        product = Product(name='Legado', price_cents=2000, description='D' * 40, ean13='7891234567895')
        session.add(product)
        session.commit()
        save_promotion(session, product.id, '10,00', '2099-01-01T12:00')
        assert product.promotion_price_cents == 1000
        assert product.description == 'D' * 40

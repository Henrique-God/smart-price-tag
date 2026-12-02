"""SQLModel entities and SQLite access.

Database table and column names retain the original schema so existing local
catalogs remain readable after Python identifiers move to English.
"""

from pathlib import Path

from sqlalchemy import Column, ForeignKey, Integer, String, event, inspect
from sqlmodel import Field, SQLModel, Session, create_engine


class AdminUser(SQLModel, table=True):
    __tablename__ = "usuario"

    id: int | None = Field(default=None, primary_key=True)
    username: str = Field(sa_column=Column("login", String(80), unique=True, index=True, nullable=False))
    password_hash: str = Field(sa_column=Column("senha_hash", String(100), nullable=False))


class Product(SQLModel, table=True):
    __tablename__ = "produto"

    id: int | None = Field(default=None, primary_key=True)
    name: str = Field(sa_column=Column("nome", String(120), nullable=False))
    price_cents: int = Field(sa_column=Column("preco_centavos", Integer, nullable=False))
    description: str = Field(sa_column=Column("descricao", String(160), nullable=False))
    measure_unit: str | None = Field(default=None, sa_column=Column("unidade_medida", String(3)))
    measure_quantity: str | None = Field(default=None, sa_column=Column("quantidade_medida", String(16)))
    ean13: str = Field(sa_column=Column("ean13", String(13), unique=True, index=True, nullable=False))
    promotion_price_cents: int | None = Field(default=None, sa_column=Column("promocao_preco_centavos", Integer, nullable=True))
    promotion_ends_at: int | None = Field(default=None, sa_column=Column("promocao_expira_em", Integer, nullable=True))


class Tag(SQLModel, table=True):
    __tablename__ = "etiqueta"

    identifier: str = Field(sa_column=Column("identificador", String(12), primary_key=True))
    product_id: int | None = Field(default=None, sa_column=Column("produto_id", Integer, ForeignKey("produto.id"), nullable=True, index=True))
    desired_version: str | None = Field(default=None, sa_column=Column("versao_desejada", String(8)))
    published_version: str | None = Field(default=None, sa_column=Column("versao_publicada", String(8)))
    confirmed_version: str | None = Field(default=None, sa_column=Column("versao_confirmada", String(8)))
    sequence: int = Field(default=0, sa_column=Column("sequencia", Integer, nullable=False, server_default="0"))
    published_sequence: int = Field(default=0, sa_column=Column("sequencia_publicada", Integer, nullable=False, server_default="0"))
    confirmed_sequence: int = Field(default=0, sa_column=Column("sequencia_confirmada", Integer, nullable=False, server_default="0"))
    pending_payload: str | None = Field(default=None, sa_column=Column("mensagem_configuracao", String))
    battery_mv: int | None = Field(default=None, sa_column=Column("tensao_mv", Integer))
    rssi: int | None = Field(default=None, sa_column=Column("rssi", Integer))
    firmware: str | None = Field(default=None, sa_column=Column("firmware", String(64)))
    last_seen_at: int | None = Field(default=None, sa_column=Column("ultima_comunicacao", Integer))
    last_received_at: int | None = Field(default=None, sa_column=Column("ultimo_recebimento", Integer))
    rejected_status_reason: str | None = Field(default=None, sa_column=Column("status_rejeitado_motivo", String(200)))
    rejected_status_at: int | None = Field(default=None, sa_column=Column("status_rejeitado_em", Integer))


class Publication(SQLModel, table=True):
    """One configuration message signed for a tag: a new row per new `seq`.

    Republishing the same retained message keeps the row (and its `seq`) and
    only records the resend time. There are no foreign keys, so the history
    survives the deletion of a product that was once linked.
    """

    __tablename__ = "publicacao"

    id: int | None = Field(default=None, primary_key=True)
    identifier: str = Field(sa_column=Column("etiqueta_identificador", String(12), nullable=False, index=True))
    sequence: int = Field(sa_column=Column("seq", Integer, nullable=False))
    version: str = Field(sa_column=Column("versao", String(8), nullable=False))
    data: str = Field(sa_column=Column("dados", String, nullable=False))
    hmac: str = Field(sa_column=Column("hmac", String(32), nullable=False))
    topic: str | None = Field(default=None, sa_column=Column("topico", String(64)))
    product_id: int | None = Field(default=None, sa_column=Column("produto_id", Integer))
    reason: str = Field(sa_column=Column("motivo", String(20), nullable=False))
    prepared_at: int = Field(sa_column=Column("preparada_em", Integer, nullable=False))
    published_at: int | None = Field(default=None, sa_column=Column("publicada_em", Integer))
    republished_at: int | None = Field(default=None, sa_column=Column("republicada_em", Integer))


def make_engine(path: Path):
    path = path.resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(f"sqlite:///{path.as_posix()}", connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _record):
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    return engine


def create_tables(engine) -> None:
    SQLModel.metadata.create_all(engine)
    # SQLite create_all does not add columns to existing catalogs.
    with engine.begin() as connection:
        for model in (Tag, Product):
            existing = {column["name"] for column in inspect(connection).get_columns(model.__tablename__)}
            for column in model.__table__.columns:
                if column.name not in existing:
                    definition = f'"{column.name}" {column.type.compile(engine.dialect)}'
                    if column.name in {"sequencia", "sequencia_publicada", "sequencia_confirmada"}:
                        definition += " NOT NULL DEFAULT 0"
                    connection.exec_driver_sql(f'ALTER TABLE {model.__tablename__} ADD COLUMN {definition}')


def session_for(engine) -> Session:
    return Session(engine)

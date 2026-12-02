"use strict";

const priceInput = document.getElementById("price");
const unitCheckbox = document.getElementById("indicate-unit");
const unitFields = document.getElementById("unit-fields");
const unitInput = document.getElementById("measure-unit");
const quantityInput = document.getElementById("measure-quantity");
const descriptionInput = document.getElementById("description");
const promotionPreview = document.getElementById("promotion-unit-preview");

function priceCents(value) {
  if (!/^(0|[1-9][0-9]{0,2})[,.][0-9]{2}$/.test(value)) return null;
  const cents = Number(value.replace(/[,.]/, ""));
  return cents >= 1 && cents <= 99999 ? cents : null;
}

function quantityMillionths(value) {
  if (!/^[0-9]{1,9}([,.][0-9]{1,6})?$/.test(value)) return null;
  const [whole, fraction = ""] = value.replace(",", ".").split(".");
  const quantity = BigInt(whole) * 1000000n + BigInt(fraction.padEnd(6, "0"));
  return quantity > 0n ? quantity : null;
}

function updateUnitDescription() {
  const cents = priceCents(priceInput?.value.trim() || "");
  priceInput.setCustomValidity(
    cents !== null ? "" : "Informe um preço de R$ 0,01 a R$ 999,99."
  );
  const enabled = Boolean(unitCheckbox?.checked || promotionPreview);
  if (unitFields) {
    unitInput.disabled = quantityInput.disabled = !enabled;
    unitInput.required = quantityInput.required = enabled;
  }
  const quantity = quantityMillionths((quantityInput?.value || promotionPreview?.dataset.quantity || "").trim());
  quantityInput?.setCustomValidity(enabled && quantity === null ? "Informe uma quantidade maior que zero, com até 6 casas decimais." : "");
  const unit = unitInput?.value || promotionPreview?.dataset.unit || "";
  let prefix = "";
  if (enabled && unit && cents !== null && quantity !== null) {
    // Integer arithmetic matches Decimal ROUND_HALF_UP on the server.
    const scaled = BigInt(cents) * 1000000n;
    const unitCents = (scaled * 2n + quantity) / (quantity * 2n);
    prefix = `${unitCents / 100n},${String(unitCents % 100n).padStart(2, "0")} R$/${unit} `;
  }
  const description = (descriptionInput?.value || promotionPreview?.dataset.description || "").trim();
  if (descriptionInput) {
    const limit = 30 - prefix.length;
    descriptionInput.maxLength = limit;
    const remaining = limit - Array.from(description).length;
    descriptionInput.setCustomValidity(remaining < 0 ? `Reduza a descrição em ${-remaining} caracteres para incluir o preço por unidade.` : "");
    document.getElementById("description-help").textContent = `${remaining} caracteres restantes (até ${limit} para o texto${enabled ? "; 30 com o preço por unidade" : ""}).`;
  }
  const preview = document.getElementById("description-preview");
  if (preview) {
    preview.textContent = enabled
      ? (prefix ? prefix + description : "Preencha preço, unidade e quantidade para ver a prévia.")
      : (description || "Preencha a descrição para ver a prévia.");
  }
}

for (const input of [priceInput, unitCheckbox, unitInput, quantityInput, descriptionInput]) {
  input?.addEventListener(input === unitCheckbox || input === unitInput ? "change" : "input", updateUnitDescription);
}
if (priceInput) updateUnitDescription();

document.getElementById("generate-ean13")?.addEventListener("click", () => {
  const random = crypto.getRandomValues(new Uint32Array(12));
  const digits = Array.from(random, value => value % 10);
  const sum = digits.reduce((total, digit, index) => total + digit * (index % 2 === 0 ? 1 : 3), 0);
  const input = document.getElementById("ean13");
  input.value = digits.join("") + ((10 - sum % 10) % 10);
  input.dispatchEvent(new Event("input", { bubbles: true }));
  input.focus();
});

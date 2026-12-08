import { useEffect, useState } from "react";
import { qty } from "../format";

function productLabel(item) {
  const name = [item.name, item.brand, item.size, item.sku].filter(Boolean).join(" · ");
  return `${name} · ${qty(item.quantity_on_hand)} ${item.unit}`;
}

export default function ProductPicker({ products, value, onChange, inputRef }) {
  const selected = products.find((item) => String(item.id) === String(value));
  const [text, setText] = useState(selected ? productLabel(selected) : "");
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const query = text.trim().toLowerCase();
  const matches = products.filter((item) => productLabel(item).toLowerCase().includes(query));

  useEffect(() => {
    if (!open) setText(selected ? productLabel(selected) : "");
  }, [open, selected]);

  function choose(item) {
    onChange(String(item.id));
    setText(productLabel(item));
    setOpen(false);
  }

  return (
    <div className="picker">
      <input
        ref={inputRef}
        role="combobox"
        aria-expanded={open}
        value={text}
        placeholder="Search products"
        onFocus={() => {
          setOpen(true);
          setActive(0);
        }}
        onChange={(event) => {
          setText(event.target.value);
          setOpen(true);
          setActive(0);
        }}
        onBlur={() => {
          window.setTimeout(() => {
            setOpen(false);
            setText(selected ? productLabel(selected) : "");
          }, 120);
        }}
        onKeyDown={(event) => {
          if (event.key === "ArrowDown") {
            event.preventDefault();
            setOpen(true);
            setActive((index) => Math.min(index + 1, Math.max(matches.length - 1, 0)));
          } else if (event.key === "ArrowUp") {
            event.preventDefault();
            setActive((index) => Math.max(index - 1, 0));
          } else if (event.key === "Enter" && open) {
            event.preventDefault();
            if (matches[active]) choose(matches[active]);
          } else if (event.key === "Escape") {
            setOpen(false);
            setText(selected ? productLabel(selected) : "");
          }
        }}
      />
      {open && (
        <ul className="picker-list" role="listbox">
          {matches.length === 0 && <li className="picker-empty">No products</li>}
          {matches.map((item, index) => (
            <li key={item.id}>
              <button
                type="button"
                className={index === active ? "active" : ""}
                onMouseDown={(event) => {
                  event.preventDefault();
                  choose(item);
                }}
              >
                {productLabel(item)}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

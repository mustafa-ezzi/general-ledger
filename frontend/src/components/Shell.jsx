import { useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { useAuth } from "../auth";
import { BRAND_SHORT } from "../brand";

function Icon({ children }) {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      {children}
    </svg>
  );
}

const stroke = {
  fill: "none",
  stroke: "currentColor",
  strokeWidth: "1.7",
  strokeLinecap: "round",
  strokeLinejoin: "round",
};

const links = [
  {
    to: "/",
    label: "Overview",
    end: true,
    icon: (
      <Icon>
        <path d="M4 10.5 12 4l8 6.5V20a1 1 0 0 1-1 1h-5v-6H10v6H5a1 1 0 0 1-1-1z" {...stroke} />
      </Icon>
    ),
  },
  {
    to: "/products",
    label: "Products",
    icon: (
      <Icon>
        <path d="M3.5 8 12 4l8.5 4L12 12z" {...stroke} />
        <path d="M3.5 8v8L12 20l8.5-4V8" {...stroke} />
        <path d="M12 12v8" {...stroke} />
      </Icon>
    ),
  },
  {
    to: "/inventory",
    label: "Inventory",
    icon: (
      <Icon>
        <path d="M4 7h16M4 12h16M4 17h10" {...stroke} />
      </Icon>
    ),
  },
  {
    to: "/warehouses",
    label: "Warehouses",
    icon: (
      <Icon>
        <path d="M3 10.5 12 4l9 6.5V20a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1z" {...stroke} />
        <path d="M9 21v-7h6v7" {...stroke} />
      </Icon>
    ),
  },
  {
    to: "/purchases",
    label: "Purchases",
    icon: (
      <Icon>
        <path d="M12 4v11" {...stroke} />
        <path d="m7.5 11.5 4.5 4.5 4.5-4.5" {...stroke} />
        <path d="M5 20h14" {...stroke} />
      </Icon>
    ),
  },
  {
    to: "/sales",
    label: "Sales",
    icon: (
      <Icon>
        <path d="M12 20V9" {...stroke} />
        <path d="m7.5 12.5 4.5-4.5 4.5 4.5" {...stroke} />
        <path d="M5 4h14" {...stroke} />
      </Icon>
    ),
  },
  {
    to: "/receivables",
    label: "Receivables",
    icon: (
      <Icon>
        <path d="M4 7h16v10H4z" {...stroke} />
        <path d="M8 12h5M8 15h8" {...stroke} />
        <path d="m16 4 3 3-3 3" {...stroke} />
      </Icon>
    ),
  },
  {
    to: "/payables",
    label: "Payables",
    icon: (
      <Icon>
        <path d="M4 7h16v10H4z" {...stroke} />
        <path d="M8 12h5M8 15h8" {...stroke} />
        <path d="m8 4-3 3 3 3" {...stroke} />
      </Icon>
    ),
  },
  {
    to: "/party-ledger",
    label: "Party ledger",
    icon: (
      <Icon>
        <path d="M6 4h9l3 3v13H6z" {...stroke} />
        <path d="M9 11h6M9 14h6M9 17h4" {...stroke} />
      </Icon>
    ),
  },
  {
    to: "/parties",
    label: "Parties",
    icon: (
      <Icon>
        <path d="M8 13a3 3 0 1 0-3-3 3 3 0 0 0 3 3z" {...stroke} />
        <path d="M16.5 12.5a2.5 2.5 0 1 0-2.5-2.5 2.5 2.5 0 0 0 2.5 2.5z" {...stroke} />
        <path d="M2.8 19a5.2 5.2 0 0 1 10.4 0" {...stroke} />
        <path d="M14 19a4.2 4.2 0 0 1 7 0" {...stroke} />
      </Icon>
    ),
  },
  {
    to: "/whatsapp",
    label: "WhatsApp",
    icon: (
      <Icon>
        <path d="M6.5 19.5 8 16.2A7.5 7.5 0 1 1 12 19.5a7.4 7.4 0 0 1-3.2-.7z" {...stroke} />
        <path d="M9.2 10.8c.3-.5.5-.5.8-.5h.5c.2 0 .4.1.5.4l.5 1.2c.1.2 0 .4-.1.6l-.3.4c-.1.1-.1.3 0 .4.4.6 1 1.1 1.6 1.4.2.1.3.1.5 0l.5-.3c.2-.1.4-.1.5 0l1.1.6c.3.1.4.3.4.6v.5c0 .3-.1.5-.5.8a3.2 3.2 0 0 1-1.6.4c-1.5 0-3.3-1-4.5-2.4-1-1.1-1.5-2.3-1.5-3.4 0-.6.2-1.1.6-1.5z" {...stroke} />
      </Icon>
    ),
  },
];

export default function Shell() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const name = user?.name || user?.username || "Admin";
  const [collapsed, setCollapsed] = useState(() => localStorage.getItem("gl_sidebar") === "1");

  function toggleSidebar() {
    setCollapsed((current) => {
      const next = !current;
      localStorage.setItem("gl_sidebar", next ? "1" : "0");
      return next;
    });
  }

  async function onLogout() {
    await logout();
    navigate("/login");
  }

  return (
    <div className={collapsed ? "app is-collapsed" : "app"}>
      <aside>
        <div className="aside-top">
          <div className="brand">
            <span className="brand-mark">{BRAND_SHORT}</span>
            <span className="brand-copy">
              <strong>Muffaddal</strong>
              <em>General Order Suppliers</em>
            </span>
          </div>
          <button
            className="collapse-btn"
            type="button"
            onClick={toggleSidebar}
            aria-expanded={!collapsed}
            aria-label={collapsed ? "Expand navigation" : "Collapse navigation"}
          >
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <path d={collapsed ? "M10 6l6 6-6 6" : "M14 6 8 12l6 6"} fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          </button>
        </div>
        <nav>
          {links.map((link) => (
            <NavLink
              key={link.to}
              to={link.to}
              end={link.end}
              title={link.label}
              className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}
            >
              {link.icon}
              <span>{link.label}</span>
            </NavLink>
          ))}
        </nav>
        <div className="aside-foot">
          <span className="avatar">{name.slice(0, 1).toUpperCase()}</span>
          <span className="who">
            <strong>{name}</strong>
          </span>
          <button className="btn ghost small" type="button" onClick={onLogout} title="Log out">
            <svg className="logout-icon" viewBox="0 0 24 24" aria-hidden="true">
              <path d="M9 6H6v12h3M10 12h8M15 9l3 3-3 3" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
            <span className="btn-label">Log out</span>
          </button>
        </div>
      </aside>
      <div className="main">
        <Outlet />
      </div>
    </div>
  );
}

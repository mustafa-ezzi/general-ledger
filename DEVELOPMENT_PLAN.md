# Inventory and Invoice Software — Development Plan

This document describes what we are building, how the pieces fit together, and the order we will build them in. Product extra fields will be added later when you provide them. The core rules below stay the same so quantity never drifts.

Phases 0 through 8 are built in `backend/` and `frontend/`. Phase 9 (Railway) is not started.

To run it locally:

1. Backend, from `backend`: `..\.venv\Scripts\python.exe manage.py runserver`
2. Frontend, from `frontend`: `npm run dev`
3. Open http://127.0.0.1:5173 and sign in with `admin` / `admin123`

Local data is SQLite until `DATABASE_URL` is set. Postgres is used automatically when that variable is present. `docker-compose.yml` starts a local Postgres if Docker is installed. Demo products, one purchase, and one sale are loaded by `manage.py seed_demo`. `manage.py check_stock` checks that every product quantity matches the ledger.

## 1. What we are building

A web app for day-to-day stock and invoicing:

| Page | What the user can do | Effect on stock |
| --- | --- | --- |
| Products | Add a product, edit it, and see all products with quantity and rate | Creating a product starts quantity at the opening stock you enter. Editing name, rate, and other details does not change stock by itself. |
| Inventory | See every stock movement: when a product was purchased or sold, and the quantity before and after | Read-only. This page is the history, not a place to type stock by hand. |
| Purchase invoice | Record a purchase of one or more products | Quantity goes **up** by the purchased quantity. |
| Sales invoice | Record a sale of one or more products | Quantity goes **down** by the sold quantity. |

Later pages (customers, suppliers, payments, reports, print/PDF) can be added on top of this base. They are listed in later phases so the first release stays accurate and usable.

## 2. Tech stack

| Layer | Choice | Role |
| --- | --- | --- |
| Frontend | React | Pages, forms, tables, and the visual design the user sees |
| Backend | Python + Django | Business rules, invoices, stock updates, and the API |
| API style | Django REST Framework | JSON endpoints the React app calls |
| Database | PostgreSQL | Products, invoices, and the inventory ledger |
| Hosting | Railway | Runs the Django API, the React app, and Postgres |

Why this split:

- React owns layout, forms, and tables.
- Django owns the rules that must stay correct: stock only changes inside a database transaction when an invoice is saved, edited, or cancelled.
- Postgres stores money and quantity as exact decimals, so `rate × quantity` does not drift the way floating-point math does.

## 3. How stock stays accurate

Stock is not edited as a loose number on the product form after the product exists. Every change is a **movement** written at the same time as the invoice.

Rules:

1. Each product has a current quantity. That number is a cached balance. The inventory ledger is the history that explains it.
2. A purchase invoice line adds quantity. A sales invoice line subtracts quantity.
3. Save, edit, and cancel of an invoice all happen in one database transaction. If any line fails, nothing is saved and stock does not change.
4. Editing an invoice reverses the old lines, then applies the new lines. The ledger keeps both the reversal and the new movement so the inventory page still shows what happened.
5. Cancelling an invoice does not delete history. It writes a reversing movement and marks the invoice cancelled.
6. A sale cannot take quantity below zero. The API rejects the invoice and tells the user which product is short and by how much.
7. Quantity and money use decimals (for example quantity `10.500`, rate `125.00`). Totals are `quantity × rate`, rounded with a single documented rule (2 decimal places for money, half-up).
8. The product list quantity must always equal the sum of that product’s ledger. A check command will compare them so we can catch mistakes during development.

Opening stock, if you enter it when creating a product, is the first ledger row: type “opening”, quantity in, no invoice.

## 4. Data we will store

Names below are the working model. Extra product fields you send later are added as columns or a small related table without changing invoice behavior.

### Product

| Field | Purpose | Notes |
| --- | --- | --- |
| Name | What the user sees | Required |
| Code / SKU | Short unique code on invoices | Required, unique |
| Unit | pcs, kg, box, etc. | Required |
| Sale rate | Default rate on a sales line | User can override on the invoice |
| Purchase rate | Default rate on a purchase line | User can override on the invoice |
| Quantity on hand | Current stock | Updated only by ledger logic |
| Reorder level | Optional warning when stock is low | Can wait until you confirm |
| Is active | Hide a product without deleting history | Inactive products stay on old invoices |
| Extra fields | To be added when you provide them | Left open on purpose |

### Party (customer or supplier)

| Field | Purpose |
| --- | --- |
| Name | Shown on the invoice |
| Type | Customer, supplier, or both |
| Phone, address | Optional contact details |

A purchase invoice needs a supplier. A sales invoice needs a customer. We store both as parties so the form pattern stays the same.

### Purchase invoice and sales invoice

Shared header:

| Field | Purpose |
| --- | --- |
| Invoice number | Unique, generated, shown to the user |
| Date | Business date of the purchase or sale |
| Party | Supplier on purchase, customer on sale |
| Status | Draft, confirmed, or cancelled |
| Notes | Optional |
| Subtotal, total | Sum of lines |

Each line:

| Field | Purpose |
| --- | --- |
| Product | Which item |
| Quantity | How many |
| Rate | Price used on this invoice (defaults from the product, editable) |
| Amount | Quantity × rate, stored so old invoices do not change if the product rate changes later |

Draft invoices do not move stock. Confirming a draft applies the movements. This lets the user fix a form before stock changes.

### Inventory ledger (one row per movement)

| Field | Purpose |
| --- | --- |
| Date and time | When it was recorded |
| Product | Which item |
| Direction | In or out |
| Quantity | How much moved |
| Balance after | Quantity on hand immediately after this row |
| Source | Opening, purchase invoice, or sales invoice |
| Source id | Link back to the invoice and line |
| Rate | Rate on that movement, for the inventory page |

The inventory page reads this table. It can filter by product, date range, and purchase vs sale.

## 5. Pages

### Products

- List: name, code, unit, quantity on hand, sale rate, purchase rate, status. Search and low-stock highlight.
- Add: form for the fields above, including opening quantity.
- Edit: change details and rates. Opening quantity is not edited here after creation; corrections go through an adjustment later if you want that. Quantity on the list always reflects real stock.
- No delete if the product appears on any invoice. The user deactivates it instead.

### Inventory

- One table of movements, newest first.
- Columns: date, product, type (opening / purchase / sale / reversal), invoice number (link), quantity in, quantity out, rate, balance after.
- Filters: product, date from–to, movement type.
- Clicking a row opens the purchase or sales invoice that caused it.

### Purchase invoice

- List of purchase invoices: number, date, supplier, total, status.
- New / edit form: header plus a line grid (product, quantity, rate, amount).
- Adding a line fills rate from the product purchase rate. The user can change it.
- Save as draft, or confirm. Confirm increases stock.
- Cancel confirms a reverse and decreases stock back.
- Print-friendly view comes after the numbers are trusted.

### Sales invoice

Same layout as purchase, with these differences:

- Party is a customer.
- Default rate is the sale rate.
- Confirm decreases stock.
- Confirm is rejected if any line would make quantity negative. The form shows the available quantity next to each product.

### App shell

- Left navigation: Products, Inventory, Purchase invoices, Sales invoices.
- Top bar: app name and the signed-in user.
- Consistent spacing, one type scale, and tables that stay readable with many rows.

Design direction: calm business software. Light background, clear table headers, one strong action color for confirm/save, red only for cancel and stock errors, green only for stock-in. Numbers are right-aligned. Dates and money use one format everywhere.

## 6. How frontend and backend work together

```text
Browser (React)
    │  HTTPS, JSON
    ▼
Django API on Railway
    │  stock rules run here, inside a DB transaction
    ▼
PostgreSQL on Railway
```

Main API groups:

| Area | Endpoints (shape) |
| --- | --- |
| Products | List, create, get, update, deactivate |
| Inventory | List movements with filters. No create endpoint for normal use. |
| Purchase invoices | List, create draft, update draft, confirm, cancel, get one |
| Sales invoices | Same as purchase |
| Parties | List and create customers and suppliers used on invoices |

The React app never computes the official stock. It can show a live line total (`quantity × rate`) while typing. On save, it displays the totals Django returns. If those differ, the server value wins and we treat that as a bug to fix.

Auth for the first version: Django login with a session or token for staff users. Roles can stay simple (one admin user) until you need cashiers vs managers.

## 7. Project layout

```text
muffaddal-general-order-suppliers/
  DEVELOPMENT_PLAN.md
  backend/                 Django project
    config/                settings, urls
    products/
    inventory/
    purchases/
    sales/
    parties/
  frontend/                React app
    src/pages/
    src/components/
    src/api/
```

Each Django app owns its models and API. Inventory is the only app allowed to change `quantity_on_hand`. Purchase and sales call that service; they do not update the product quantity themselves.

## 8. Development phases

Each phase ends with something you can click through. We do not start the next phase’s features until the current phase matches the exit checks.

### Phase 0 — Setup

**Goal:** Empty apps run locally and on Railway.

- Create the Django project and React app in this repo.
- Add Postgres locally (or a Railway Postgres URL for dev).
- Environment variables for database URL, secret key, and allowed origins. No secrets in git.
- React talks to Django through a configurable API base URL.
- Railway: one Postgres service, one Django service, one React static/web service.

**Exit:** Both apps start, Django connects to Postgres, React loads a placeholder home page.

### Phase 1 — Shell, auth, and design base

**Goal:** The app looks like the product we will keep, before business screens exist.

- Login and logout.
- App shell: sidebar, top bar, page title, empty states.
- Shared form, table, button, number, and date styles.
- Error and success messages in one pattern.

**Exit:** You can log in and move between empty Products, Inventory, Purchases, and Sales pages. Layout holds together on a laptop width and a narrow window.

### Phase 2 — Products

**Goal:** Add, edit, and list products with quantity and both rates.

- Product model and API.
- List, add, and edit pages.
- Opening quantity writes the first ledger row and sets quantity on hand.
- Search by name and code.
- Extra fields: when you send them, we add them in this phase or as a small follow-up before invoices if they must appear on the product form first.

**Exit:** Create a product with opening stock 10. List shows quantity 10. Edit the rate. Quantity stays 10. Inactive products disappear from pickers but remain in the database.

### Phase 3 — Parties

**Goal:** Suppliers and customers exist before invoices need them.

- Party model and a simple add/list UI (can live inside the invoice form as “add new” plus a small manage page).

**Exit:** You can pick a supplier and a customer, and add one without leaving the flow for long.

### Phase 4 — Purchase invoices

**Goal:** Buying stock increases quantity.

- Purchase header, lines, draft, confirm, cancel.
- Confirm writes “in” ledger rows and increases quantity.
- Edit of a confirmed invoice rewrites movements safely, or we lock confirmed invoices and only allow cancel. **Decision for v1:** confirmed invoices are locked; corrections are cancel + new invoice. That is easier to keep accurate. We can add full edit later if you need it.
- Line amount and invoice total calculated on the server.

**Exit:** Product at 10. Confirm a purchase of 5. Product list shows 15. Inventory shows the purchase row with balance 15. Cancel returns quantity to 10 and shows the reversal.

### Phase 5 — Sales invoices

**Goal:** Selling stock decreases quantity and cannot oversell.

- Same invoice UX as purchase.
- Confirm writes “out” ledger rows.
- Reject when quantity is not enough. Show available stock on the line.
- Cancel puts quantity back.

**Exit:** Product at 15. Sale of 4 ends at 11. Sale of 100 is rejected and stock stays 11. Cancel of the sale of 4 returns stock to 15.

### Phase 6 — Inventory page

**Goal:** The full history is visible and tied to invoices.

- Movement list with filters: product, date range, purchase, sale, opening, reversal.
- Running balance matches the product quantity for the latest row of each product.
- Invoice number links to the purchase or sales document.

**Exit:** After the phase 4 and 5 checks, every movement is on this page and the newest balance equals the product quantity.

### Phase 7 — Accuracy pass

**Goal:** Prove the numbers before we polish.

- Server-side tests for: purchase in, sale out, cancel, oversell, two lines of the same product on one invoice, decimal quantity, and money rounding.
- A management command that checks `product.quantity_on_hand` against the ledger sum for every product.
- Forms show server errors clearly (short stock, duplicate code, missing party).

**Exit:** Automated tests for those cases pass, and the check command reports zero mismatches on the demo data.

### Phase 8 — Design and daily-use polish

**Goal:** The screens feel finished.

- Spacing, alignment of numbers, empty states, loading states.
- Keyboard-friendly invoice lines (add row, move between quantity and rate).
- Low-stock marker on the product list.
- Invoice detail page that is readable enough to check a bill on screen.
- Basic print stylesheet for an invoice (optional in this phase if you want paper later).

**Exit:** You can run a small real sequence — add products, purchase, sell, open inventory — without layout jumps or confusing errors.

### Phase 9 — Railway deployment

**Goal:** The same app runs on the server, not only on your machine.

- Production settings: debug off, allowed hosts, CORS limited to the frontend URL, HTTPS.
- Postgres on Railway, migrations on deploy.
- React build served over HTTPS and pointed at the production API.
- One admin user created through a secure command, not a password in the repo.

**Exit:** You can log in on the Railway URL and repeat the phase 5 stock checks there.

### Later, not in the first build

Hold these until the phases above are solid:

- Payments and due balances
- PDF download
- Multi-user roles
- Stock adjustment screen (damage, count correction) as its own ledger type
- Reports: stock valuation, sales by day, purchase by supplier
- The extra product fields, as soon as you list them (they can land in phase 2 if you send them before that phase ends)

## 9. How development will run

1. **One phase at a time.** We finish the exit checks before starting the next phase’s screens.
2. **Backend rule first, then the page.** For invoices, the stock transaction and tests land before the form is treated as done. A nice form on wrong numbers is a failed phase.
3. **You review at the end of each phase** on a running app: click the path, not only look at a screenshot.
4. **Your field list slots into Product** without reopening stock rules. Send name, type (text, number, date, yes/no), and whether it is required.
5. **Git.** Small commits per phase. No secrets. `DEVELOPMENT_PLAN.md` stays in the repo and we update it when a decision changes (for example if you later want confirmed invoices to be editable).
6. **Local then Railway.** Phases 0–8 are proven locally. Phase 9 repeats the stock checks on Railway so environment differences show up before real use.
7. **Demo data.** A small set of products and one purchase plus one sale so every page has something honest to show.

Suggested order of work inside a phase:

1. Models and migrations
2. Stock or validation service
3. API
4. Tests for the risky cases
5. React page
6. Click-through against the exit list

## 10. Decisions already made

| Topic | Decision |
| --- | --- |
| Stock source | Ledger plus a cached quantity on the product, updated together |
| When stock moves | Only when an invoice is confirmed or cancelled, plus opening stock on create |
| Editing a confirmed invoice | Not in v1. Cancel and create a new one |
| Oversell | Blocked |
| Money | Decimal, 2 places, half-up |
| Rates on old invoices | Stored on the line, so changing the product rate does not rewrite history |
| Delete | No hard delete of products or invoices that have history |

## 11. What we still need from you

Send these when you can. Phase 2 can start with the fields already listed and grow when your list arrives.

- Extra product fields (label, type, required or not)
- Currency symbol and whether rates include tax
- Whether quantity can be fractional (kg) or whole units only
- Invoice number format (example: `PUR-0001`, `SAL-0001`)
- Business name to show in the header
- Any fields you want on the customer / supplier besides name and phone

Until those arrive, defaults are: no tax line, decimal quantity allowed, invoice numbers `PUR-0001` and `SAL-0001`, currency shown as a plain amount with two decimals.

import { Navigate, Outlet, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "./auth";
import Shell from "./components/Shell";
import { PageHeader, Splash } from "./components/Ui";
import Home from "./pages/Home";
import Inventory from "./pages/Inventory";
import InvoiceDetail from "./pages/InvoiceDetail";
import InvoiceForm from "./pages/InvoiceForm";
import InvoiceList from "./pages/InvoiceList";
import Login from "./pages/Login";
import Parties from "./pages/Parties";
import PartyLedger from "./pages/PartyLedger";
import Products from "./pages/Products";
import Settlement from "./pages/Settlement";
import Warehouses from "./pages/Warehouses";
import WhatsApp from "./pages/WhatsApp";

function RequireAuth() {
  const { user, ready } = useAuth();
  if (!ready) return <Splash />;
  if (!user) return <Navigate to="/login" replace />;
  return <Outlet />;
}

function PublicOnly() {
  const { user, ready } = useAuth();
  if (!ready) return <Splash />;
  if (user) return <Navigate to="/" replace />;
  return <Outlet />;
}

function NotFound() {
  return (
    <div className="page">
      <PageHeader title="Page not found" />
    </div>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <Routes>
        <Route element={<PublicOnly />}>
          <Route path="/login" element={<Login />} />
        </Route>
        <Route element={<RequireAuth />}>
          <Route element={<Shell />}>
            <Route index element={<Home />} />
            <Route path="products" element={<Products />} />
            <Route path="inventory" element={<Inventory />} />
            <Route path="purchases" element={<InvoiceList kind="purchase" />} />
            <Route path="purchases/new" element={<InvoiceForm kind="purchase" />} />
            <Route path="purchases/:id" element={<InvoiceDetail kind="purchase" />} />
            <Route path="purchases/:id/edit" element={<InvoiceForm kind="purchase" />} />
            <Route path="sales" element={<InvoiceList kind="sale" />} />
            <Route path="sales/new" element={<InvoiceForm kind="sale" />} />
            <Route path="sales/:id" element={<InvoiceDetail kind="sale" />} />
            <Route path="sales/:id/challan" element={<InvoiceDetail kind="sale" variant="challan" />} />
            <Route path="sales/:id/edit" element={<InvoiceForm kind="sale" />} />
            <Route path="warehouses" element={<Warehouses />} />
            <Route path="parties" element={<Parties />} />
            <Route path="receivables" element={<Settlement kind="receivable" />} />
            <Route path="payables" element={<Settlement kind="payable" />} />
            <Route path="party-ledger" element={<PartyLedger />} />
            <Route path="whatsapp" element={<WhatsApp />} />
            <Route path="*" element={<NotFound />} />
          </Route>
        </Route>
      </Routes>
    </AuthProvider>
  );
}

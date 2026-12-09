import { Toasts } from "./components/ui/Toast";
import AppRoutes from "./routes";

export default function App() {
  return (
    <>
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:rounded focus:bg-white focus:px-3 focus:py-2">Skip to content</a>
      <AppRoutes />
      <Toasts />
    </>
  );
}

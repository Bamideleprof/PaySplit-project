import { useState } from "react";
import { Modal } from "../../components/ui/Modal";
import { ForgotPassword } from "./ForgotPassword";
import { LoginForm } from "./LoginForm";
import { RegisterForm } from "./RegisterForm";
import { VerifyEmailForm } from "./VerifyEmailForm";
import { resendCode } from "../../api/auth";

export type AuthMode = "login" | "register" | "verify" | "forgot";

export function AuthModal({ mode, onMode, onClose, onVerified }: { mode: AuthMode | null; onMode: (m: AuthMode) => void; onClose: () => void; onVerified: () => void }) {
  const [email, setEmail] = useState("");
  if (!mode) return null;
  const titles: Record<AuthMode, [string, string]> = {
    login: ["Welcome back!", "Please enter your details, to log in to your account"],
    register: ["Create an account", "Enter your details to get started"],
    verify: ["Please check your email", "Enter the 6-digit code to verify your email"],
    forgot: ["Reset your password", "We'll email you a code"],
  };
  return (
    <Modal open onClose={onClose} title={titles[mode][0]} subtitle={titles[mode][1]}>
      {mode === "login" && <LoginForm onForgot={() => onMode("forgot")} onRegister={() => onMode("register")}
        onNeedVerify={(e) => { setEmail(e); resendCode(e).catch(() => undefined); onMode("verify"); }} />}
      {mode === "register" && <RegisterForm onLogin={() => onMode("login")} onDone={(e) => { setEmail(e); onMode("verify"); }} />}
      {mode === "verify" && <VerifyEmailForm email={email} onVerified={onVerified} />}
      {mode === "forgot" && <ForgotPassword onDone={() => onMode("login")} />}
    </Modal>
  );
}

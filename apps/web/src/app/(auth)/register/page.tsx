import type { Metadata } from "next";

import { RegisterForm } from "./register-form";

export const metadata: Metadata = {
  title: "Create an account",
  description: "Create a StockFlow workspace and owner account.",
};

export default function RegisterPage() {
  return <RegisterForm />;
}

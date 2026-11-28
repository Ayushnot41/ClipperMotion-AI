"use client";

import React from "react";
import { useRouter } from "next/navigation";
import { SignInGate } from "@/components/SignInGate";

export default function LoginPage() {
  const router = useRouter();
  return <SignInGate onSuccess={() => router.push("/dashboard")} />;
}

"use client";

import React, { useState } from "react";
import { motion } from "framer-motion";
import { Loader2 } from "lucide-react";
import { BrandMark } from "@/components/BrandMark";
import { loginWithGoogleToken, loginWithOAuth, loginWithProvider } from "@/lib/clip-api";
import { useStudio } from "@/lib/store";

interface SignInGateProps {
  onSuccess?: () => void;
}

export function SignInGate({ onSuccess }: SignInGateProps) {
  const { setUser, backendOnline } = useStudio();
  const [email, setEmail] = useState("");
  const [loadingProvider, setLoadingProvider] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const handleGoogleLogin = async () => {
    setErrorMsg(null);
    setLoadingProvider("google");
    try {
      const res = backendOnline ? await loginWithOAuth("google") : await loginWithGoogleToken({
        name: "Ayush Creator",
        email: "ayush.creator@gmail.com",
      });
      setUser(res.user);
      onSuccess?.();
    } catch {
      setErrorMsg("Unable to sign in with Google right now.");
    } finally {
      setLoadingProvider(null);
    }
  };

  const handleProvider = async (
    provider: "apple" | "twitch" | "kick" | "email"
  ) => {
    setErrorMsg(null);
    if (provider === "email" && !email.includes("@")) {
      setErrorMsg("Enter a valid email address to continue.");
      return;
    }
    setLoadingProvider(provider);
    try {
      if (backendOnline && provider === "apple") throw new Error("Apple sign-in is unavailable in this local studio.");
      const res = backendOnline && (provider === "twitch" || provider === "kick") ? await loginWithOAuth(provider) : await loginWithProvider(
        provider,
        provider === "email" ? email.trim() : undefined
      );
      setUser(res.user);
      onSuccess?.();
    } catch {
      setErrorMsg("Authentication failed. Please try again.");
    } finally {
      setLoadingProvider(null);
    }
  };

  return (
    <div className="relative min-h-screen w-full overflow-hidden bg-[#09090b] text-white">
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 select-none overflow-hidden opacity-45"
      >
        <div className="mx-auto flex h-full max-w-6xl flex-col items-center justify-center gap-12 px-8">
          <div className="text-center text-6xl font-bold tracking-tight text-white/20">
            ClipperMotion AI
          </div>
          <div className="h-16 w-full max-w-2xl rounded-2xl border border-white/10 bg-zinc-800/60" />
          <div className="grid w-full grid-cols-5 gap-4 pt-8">
            {[
              "from-violet-700/40 to-zinc-900",
              "from-sky-700/40 to-zinc-900",
              "from-fuchsia-700/40 to-zinc-900",
              "from-emerald-700/40 to-zinc-900",
              "from-amber-700/40 to-zinc-900",
            ].map((grad, idx) => (
              <div
                key={idx}
                className={`h-32 rounded-xl border border-white/10 bg-gradient-to-br ${grad}`}
              />
            ))}
          </div>
        </div>
      </div>

      <div
        className="relative z-10 flex min-h-screen w-full flex-col items-center justify-center px-4 py-10"
        style={{
          background: "rgba(0, 0, 0, 0.72)",
          backdropFilter: "blur(7.5px)",
        }}
      >
        <div className="fixed left-6 top-6 md:left-12 md:top-10">
          <BrandMark showFreeBadge />
        </div>

        <motion.div
          initial={{ opacity: 0, y: 14, scale: 0.98 }}
          animate={{ opacity: 1, y: 0, scale: 1 }}
          transition={{ duration: 0.28, ease: [0.22, 1, 0.36, 1] }}
          className="w-full max-w-[420px] rounded-[32px] border border-white/10 bg-[#444444]/50 p-6 pt-8 shadow-2xl backdrop-blur-[40px]"
        >
          <div className="flex flex-col items-center gap-1.5 text-center">
            <h1 className="w-[92%] text-[24px] font-semibold leading-tight tracking-[-0.8px] text-[#fafafa]">
              Finish signing up to get your free clips
            </h1>
            <p className="text-[15px] leading-5 text-white/55">
              100% Free forever. No credit card required. No watermark.
            </p>
          </div>

          <div className="mt-5 flex flex-col gap-3">
            <button
              type="button"
              onClick={handleGoogleLogin}
              disabled={loadingProvider !== null}
              className="flex h-[40px] w-full cursor-pointer items-center justify-center gap-2.5 rounded-[10px] bg-white/10 px-4 text-sm font-medium text-white shadow-sm transition-colors hover:bg-white/[0.18] disabled:opacity-50"
            >
              {loadingProvider === "google" ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <svg
                  width="18"
                  height="18"
                  viewBox="0 0 18 18"
                  fill="none"
                  xmlns="http://www.w3.org/2000/svg"
                >
                  <path
                    fillRule="evenodd"
                    clipRule="evenodd"
                    d="M17.64 9.20454C17.64 8.56636 17.5827 7.95272 17.4764 7.36363H9V10.845H13.8436C13.635 11.97 13.0009 12.9232 12.0477 13.5614V15.8195H14.9564C16.6582 14.2527 17.64 11.9454 17.64 9.20454Z"
                    fill="#4285F4"
                  />
                  <path
                    fillRule="evenodd"
                    clipRule="evenodd"
                    d="M9 18C11.43 18 13.4673 17.1941 14.9564 15.8196L12.0477 13.5614C11.2418 14.1014 10.2109 14.4205 9 14.4205C6.65591 14.4205 4.67182 12.8373 3.96409 10.71H0.957275V13.0418C2.43818 15.9832 5.48182 18 9 18Z"
                    fill="#34A853"
                  />
                  <path
                    fillRule="evenodd"
                    clipRule="evenodd"
                    d="M3.96409 10.71C3.78409 10.17 3.68182 9.59318 3.68182 8.99999C3.68182 8.40681 3.78409 7.82999 3.96409 7.28999V4.95818H0.957273C0.347727 6.17318 0 7.54772 0 8.99999C0 10.4523 0.347727 11.8268 0.957273 13.0418L3.96409 10.71Z"
                    fill="#FBBC05"
                  />
                  <path
                    fillRule="evenodd"
                    clipRule="evenodd"
                    d="M9 3.57955C10.3214 3.57955 11.5077 4.03364 12.4405 4.92545L15.0218 2.34409C13.4632 0.891818 11.4259 0 9 0C5.48182 0 2.43818 2.01682 0.957275 4.95818L3.96409 7.29C4.67182 5.16273 6.65591 3.57955 9 3.57955Z"
                    fill="#EA4335"
                  />
                </svg>
              )}
              <span>Continue with Google</span>
            </button>

            <button
              type="button"
              onClick={() => handleProvider("apple")}
              disabled={loadingProvider !== null}
              className="flex h-[40px] w-full cursor-pointer items-center justify-center gap-2.5 rounded-[10px] bg-white/10 px-4 text-sm font-medium text-white shadow-sm transition-colors hover:bg-white/[0.18] disabled:opacity-50"
            >
              {loadingProvider === "apple" ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <svg
                  width="18"
                  height="18"
                  viewBox="0 0 18 18"
                  fill="none"
                  xmlns="http://www.w3.org/2000/svg"
                >
                  <path
                    d="M16.344 14.0277C16.0718 14.6565 15.7496 15.2354 15.3762 15.7676C14.8673 16.4932 14.4507 16.9954 14.1296 17.2742C13.6319 17.732 13.0985 17.9664 12.5274 17.9798C12.1175 17.9798 11.623 17.8631 11.0475 17.6264C10.4701 17.3909 9.93938 17.2742 9.45421 17.2742C8.94533 17.2742 8.39955 17.3909 7.81583 17.6264C7.23115 17.8631 6.76016 17.9864 6.40007 17.9987C5.85242 18.022 5.30654 17.7809 4.76168 17.2742C4.41391 16.9709 3.97892 16.451 3.45782 15.7143C2.89874 14.9276 2.42408 14.0155 2.07899 13.0255C1.69333 11.8522 1.5 10.7645 1.5 9.71138C1.5 8.50508 1.76066 7.46464 2.28275 6.59278C2.69307 5.89247 3.23894 5.34004 3.92215 4.93449C4.60535 4.52895 5.34355 4.32229 6.13852 4.30907C6.57351 4.30907 7.14402 4.44362 7.85278 4.70806C8.55967 4.97338 9.01358 5.10794 9.21255 5.10794C9.36113 5.10794 9.86055 4.9506 10.7203 4.63694C11.5286 4.34606 12.2108 4.22563 12.7697 4.27307C14.2841 4.39529 15.4218 4.99227 16.1784 6.06779C14.824 6.88844 14.1541 8.03794 14.1674 9.51233C14.1796 10.6611 14.5955 11.6166 15.4151 12.3755C15.7862 12.7277 16.2007 12.9999 16.6617 13.1933C16.5617 13.4832 16.4562 13.761 16.344 14.0277ZM12.8708 0.360297C12.8708 1.2605 12.5419 2.10102 11.8863 2.879C11.0953 3.80386 10.1384 4.33829 9.10072 4.25396C9.08755 4.14596 9.08049 4.0323 9.08049 3.91286C9.08049 3.04866 9.45611 2.1238 10.1242 1.36761C10.4577 0.984722 10.8819 0.666365 11.3963 0.412406C11.9097 0.162236 12.3952 0.0238863 12.8519 0.000194549C12.8652 0.120538 12.8708 0.240889 12.8708 0.360286V0.360297Z"
                    fill="white"
                  />
                </svg>
              )}
              <span>Continue with Apple</span>
            </button>

            <div className="grid grid-cols-2 gap-2">
              <button
                type="button"
                onClick={() => handleProvider("twitch")}
                disabled={loadingProvider !== null}
                className="flex h-[38px] cursor-pointer items-center justify-center gap-2 rounded-[10px] border border-purple-500/30 bg-[#9146FF]/20 px-3 text-xs font-semibold text-purple-200 transition-colors hover:bg-[#9146FF]/35 disabled:opacity-50"
              >
                <span>Twitch</span>
              </button>
              <button
                type="button"
                onClick={() => handleProvider("kick")}
                disabled={loadingProvider !== null}
                className="flex h-[38px] cursor-pointer items-center justify-center gap-2 rounded-[10px] border border-emerald-500/30 bg-[#53FC18]/15 px-3 text-xs font-semibold text-emerald-200 transition-colors hover:bg-[#53FC18]/25 disabled:opacity-50"
              >
                <span>Kick</span>
              </button>
            </div>

            <div className="my-1 flex items-center select-none">
              <div className="h-px flex-1 bg-white/10" />
              <span className="mx-4 text-xs text-white/50">
                or continue with email
              </span>
              <div className="h-px flex-1 bg-white/10" />
            </div>

            <form
              onSubmit={(e) => {
                e.preventDefault();
                handleProvider("email");
              }}
              className="flex flex-col gap-3"
            >
              <input
                type="email"
                aria-label="email"
                placeholder="Enter email address"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="h-11 w-full rounded-[10px] border border-white/10 bg-black/25 px-4 text-sm text-white placeholder:text-white/40 focus:border-white/30 focus:outline-none"
              />
              {errorMsg && (
                <p className="text-center text-xs text-rose-400">{errorMsg}</p>
              )}
              <button
                type="submit"
                disabled={loadingProvider !== null}
                className="flex h-10 w-full cursor-pointer items-center justify-center rounded-[10px] bg-white text-sm font-semibold text-zinc-950 shadow transition-colors hover:bg-zinc-200 disabled:opacity-50"
              >
                {loadingProvider === "email" ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  "Continue with email"
                )}
              </button>
            </form>

            <div className="pt-2 text-center text-xs leading-5 text-white/55">
              <div className="mb-3 text-sm text-white/80">
                Facebook user? Login{" "}
                <button
                  type="button"
                  onClick={handleGoogleLogin}
                  className="cursor-pointer font-semibold text-white underline-offset-2 hover:underline"
                >
                  here
                </button>
              </div>
              <p>
                By continuing, you agree to ClipperMotion&apos;s Terms of
                Service and Privacy Policy. Always free, 0 watermark.
              </p>
            </div>
          </div>
        </motion.div>
      </div>
    </div>
  );
}

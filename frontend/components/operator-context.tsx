"use client";
import { createContext, useContext, useState } from "react";
import type { Principal } from "@/lib/response";

type Access = {
  accessKey: string;
  principal: Principal | null;
  identity: (key: string, user: Principal | null) => void;
};
const Context = createContext<Access | null>(null);
export function OperatorProvider({ children }: { children: React.ReactNode }) {
  const [accessKey, setKey] = useState(""),
    [principal, setPrincipal] = useState<Principal | null>(null);
  return (
    <Context.Provider
      value={{
        accessKey,
        principal,
        identity: (key, user) => {
          setKey(key);
          setPrincipal(user);
        },
      }}
    >
      {children}
    </Context.Provider>
  );
}
export function useOperator() {
  const value = useContext(Context);
  if (!value) throw new Error("Operator context is required.");
  return value;
}

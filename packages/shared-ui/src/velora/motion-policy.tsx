import { createContext, useContext, type ReactNode } from "react";
import { MotionConfig, useReducedMotion as useSystemReducedMotion } from "motion/react";

const Paused = createContext(false);

/** Explicit preview pause can only reduce motion, never override the OS preference. */
export function MotionPolicy({ paused, children }: { paused: boolean; children: ReactNode }) {
  const inherited = useContext(Paused);
  const effective = inherited || paused;
  return <Paused.Provider value={effective}>
    <MotionConfig reducedMotion={effective ? "always" : "user"}>{children}</MotionConfig>
  </Paused.Provider>;
}

export function useReducedMotion(): boolean {
  const system = useSystemReducedMotion();
  return useContext(Paused) || system === true;
}

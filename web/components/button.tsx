import type { ComponentProps } from "react";
import { Slot } from "@radix-ui/react-slot";
import { cva, type VariantProps } from "class-variance-authority";
import { clsx } from "clsx";
import { twMerge } from "tailwind-merge";

const button = cva("button", {
  variants: {
    variant: {
      primary: "button-primary",
      secondary: "button-secondary",
      subtle: "button-subtle",
    },
  },
  defaultVariants: { variant: "secondary" },
});

export function Button({
  variant, className, asChild = false, ...props
}: ComponentProps<"button"> & VariantProps<typeof button> & { asChild?: boolean }) {
  const Element = asChild ? Slot : "button";
  return <Element className={twMerge(clsx(button({ variant }), className))} {...props} />;
}

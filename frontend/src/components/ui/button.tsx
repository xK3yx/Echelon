"use client";

import * as React from "react";
import { Slot } from "@radix-ui/react-slot";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const buttonVariants = cva(
  "inline-flex items-center justify-center whitespace-nowrap rounded-sm font-sans text-sm font-bold transition-colors disabled:pointer-events-none disabled:opacity-50",
  {
    variants: {
      variant: {
        // Primary non-steer action: white fill, ground text.
        default: "bg-white text-ground hover:bg-ink",
        // The person's own steering action ("More like this"). The only
        // coral control; one per screen. Allowlisted by the coral grep test.
        steer: "bg-coral text-ground hover:bg-coral/90",
        // Outline: transparent, Control edge, Text. "Not for me", "Restore".
        outline:
          "border border-edge bg-transparent text-ink hover:bg-panel hover:text-white",
        // Errors are said in words, not colour: destructive is an outline too.
        destructive:
          "border border-edge bg-transparent text-ink hover:bg-panel hover:text-white",
        secondary:
          "border border-edge bg-panel text-ink hover:text-white",
        ghost: "text-ink hover:bg-panel hover:text-white",
        link: "text-ink underline underline-offset-4 hover:text-white",
      },
      size: {
        default: "h-11 px-4 py-3",
        sm: "h-11 px-3 sm:h-9",
        lg: "h-12 px-8",
        icon: "h-11 w-11",
      },
    },
    defaultVariants: {
      variant: "default",
      size: "default",
    },
  },
);

export interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof buttonVariants> {
  asChild?: boolean;
}

const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant, size, asChild = false, ...props }, ref) => {
    const Comp = asChild ? Slot : "button";
    return (
      <Comp
        className={cn(buttonVariants({ variant, size, className }))}
        ref={ref}
        {...props}
      />
    );
  },
);
Button.displayName = "Button";

export { Button, buttonVariants };

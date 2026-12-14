"use client";

import * as React from "react";

export interface SelectTriggerProps {
  children: React.ReactNode;
  onSelect: (value: string) => void;
  disabled?: boolean;
}

export interface SelectContentProps {
  children: React.ReactNode;
  onSelect: (value: string) => void;
}

export const Select = React.forwardRef<
  HTMLDivElement,
  React.ComponentPropsWithoutRef<"div"> &
  { placeholder?: string; onSearch?: (value: string) => void }
>(({ className, children, placeholder = "Select", ...props }, ref) => {
  return (
    <div
      className={className}
      {...props}
    >
      <div
        className="relative flex items-center rounded-md border border-gray-500 bg-white px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-transparent"
      >
        <span className="relative flex items-center flex-1 pl-1">
          <span id="select-string" className="relative flex flex-1 select-none truncate">
            {placeholder}
          </span>
        </span>
      </div>
      <Menu className="mt-1 w-64 rounded-md border border-gray-500 bg-white shadow-lg z-10">
        <MenuContent>
          {children}
        </MenuContent>
      </Menu>
    </div>
  );
});

Select.displayName = "Select";

const Menu = React.forwardRef<HTMLDivElement, React.ComponentPropsWithoutRef<"div">>(({ className, children }, ref) => {
  return (
    <div
      ref={ref}
      className={className}
    >
      {children}
    </div>
  );
});

const MenuContent = React.forwardRef<HTMLDivElement, React.ComponentPropsWithoutRef<"div">>(({ className, children }, ref) => {
  return (
    <div
      ref={ref}
      className={className}
    >
      {children}
    </div>
  );
});

MenuContent.displayName = "MenuContent";
Menu.displayName = "Menu";
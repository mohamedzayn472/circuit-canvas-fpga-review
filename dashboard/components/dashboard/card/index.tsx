import React from "react";
import { Card, CardHeader, CardContent } from "@/components/ui/card";
import { cn } from "@/lib/utils";

interface DashboardCardProps extends Omit<React.ComponentProps<typeof Card>, "title"> {
  title: string;
  addon?: React.ReactNode;
  intent?: "default" | "success";
  children: React.ReactNode;
}

export default function DashboardCard({ title, addon, intent = "default", children, className, ...props }: DashboardCardProps) {
  return (
    <Card className={cn("obs-data-card", className)} {...props}>
      <CardHeader className="flex items-center justify-between">
        <h2 className={cn("text-sm font-semibold", intent === "success" && "text-success")}>{title}</h2>
        {addon && <div>{addon}</div>}
      </CardHeader>
      <CardContent className="flex-1 relative">{children}</CardContent>
    </Card>
  );
}

"use client";

import * as React from "react";
import Link from "next/link";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  Legend,
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
  LineChart,
  Line,
  CartesianGrid,
} from "recharts";
import {
  Building2,
  Package,
  Users,
  TrendingUp,
  DollarSign,
  Clipboard,
  Clock,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

import { useState, useEffect, useRef } from "react";

const DEFAULT_TIMEFRAME = "30d";

export default function DashboardPage() {
  const [overview, setOverview] = useState({
    total_products: 47,
    total_inventory_quantity: 1250,
    total_inventory_value: 285000,
    total_warehouses: 3,
    total_suppliers: 12,
    total_customers: 890,
    total_sales: 450000,
    pending_orders: 23,
    completed_orders: 156,
    low_stock_products: 8,
  });

  const [salesData, setSalesData] = useState([
    { period: "Jan", total_revenue: 12000 },
    { period: "Feb", total_revenue: 15500 },
    { period: "Mar", total_revenue: 18200 },
    { period: "Apr", total_revenue: 14800 },
    { period: "May", total_revenue: 21500 },
    { period: "Jun", total_revenue: 19200 },
  ]);

  const [topProducts, setTopProducts] = useState([
    { name: "Product A", revenue: 15000 },
    { name: "Product B", revenue: 12500 },
    { name: "Product C", revenue: 10800 },
  ]);

  const [inventoryData, setInventoryData] = useState({
    total_stock_quantity: 1250,
    inventory_valuation: 285000,
    low_stock_products: 8,
    out_of_stock_products: 3,
    stock_by_warehouse: [
      { warehouse_name: "Warehouse A", stock: 500 },
      { warehouse_name: "Warehouse B", stock: 400 },
      { warehouse_name: "Warehouse C", stock: 350 },
    ],
    fast_moving_products: [
      { product_name: "Product A", total_moved: 150 },
      { product_name: "Product B", total_moved: 120 },
    ],
    slow_moving_products: [
      { product_name: "Product X", movement_count: 2 },
      { product_name: "Product Y", movement_count: 1 },
    ],
  });

  const [orderData, setOrderData] = useState({
    total_orders: 179,
    pending_orders: 23,
    processing_orders: 15,
    completed_orders: 156,
    cancelled_orders: 8,
    status_distribution: {
      pending: 23,
      processing: 15,
      completed: 156,
      cancelled: 8,
    },
    average_order_value: 251.4,
    recent_orders: [
      { order_number: "SO-0042", status: "pending", total_amount: 89.99, date: "2024-01-15" },
      { order_number: "SO-0043", status: "processing", total_amount: 150.5, date: "2024-01-14" },
      { order_number: "SO-0044", status: "completed", total_amount: 230, date: "2024-01-13" },
    ],
  });

  const [recentActivities, setRecentActivities] = useState([
    { id: "1", type: "sales_order.created", description: "Sales order SO-0042 created", timestamp: "2024-01-15T10:30:00Z" },
    { id: "2", type: "inventory.ISSUE", description: "Inventory issue for Product A", timestamp: "2024-01-14T14:15:00Z" },
    { id: "3", type: "sales_order.created", description: "Sales order SO-0043 created", timestamp: "2024-01-14T09:45:00Z" },
    { id: "4", type: "inventory.RESERVATION", description: "Reservation for Product B", timestamp: "2024-01-13T16:20:00Z" },
  ]);

  return (
    <div className="min-h-screen bg-background p-6">
      <header className="mb-6">
        <nav className="flex items-center justify-between flex-wrap gap-4">
          <div className="flex items-center gap-3">
            <Building2 className="h-6 w-6 text-primary" />
            <span className="text-xl font-bold">StockFlow</span>
          </div>
          <div className="flex items-center gap-2">
            <span className="text-sm text-muted-foreground">
              Tenant Overview
            </span>
          </div>
        </nav>
      </header>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-6 gap-4 mb-6">
        <Card className="h-full">
          <CardHeader className="p-4 border-b">
            <CardTitle className="flex items-center gap-2">
              <Package className="h-4 w-4 text-muted-foreground" />
              Total Products
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-3xl font-bold text-primary">{overview.total_products}</div>
            <p className="text-sm text-muted-foreground">Total products in system</p>
          </CardContent>
        </Card>

        <Card className="h-full">
          <CardHeader className="p-4 border-b">
            <CardTitle className="flex items-center gap-2">
              <DollarSign className="h-4 w-4 text-muted-foreground" />
              Inventory Value
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-3xl font-bold text-primary">
              ${overview.total_inventory_value.toLocaleString()}
            </div>
            <p className="text-sm text-muted-foreground">Total inventory value</p>
          </CardContent>
        </Card>

        <Card className="h-full">
          <CardHeader className="p-4 border-b">
            <CardTitle className="flex items-center gap-2">
              <Package className="h-4 w-4 text-muted-foreground" />
              Inventory Quantity
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-3xl font-bold text-primary">
              {overview.total_inventory_quantity}
            </div>
            <p className="text-sm text-muted-foreground">Total items in stock</p>
          </CardContent>
        </Card>

        <Card className="h-full">
          <CardHeader className="p-4 border-b">
            <CardTitle className="flex items-center gap-2">
              <Building2 className="h-4 w-4 text-muted-foreground" />
              Warehouses
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-3xl font-bold text-primary">
              {overview.total_warehouses}
            </div>
            <p className="text-sm text-muted-foreground">Total warehouses</p>
          </CardContent>
        </Card>

        <Card className="h-full">
          <CardHeader className="p-4 border-b">
            <CardTitle className="flex items-center gap-2">
              <Users className="h-4 w-4 text-muted-foreground" />
              Suppliers
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-3xl font-bold text-primary">
              {overview.total_suppliers}
            </div>
            <p className="text-sm text-muted-foreground">Total suppliers</p>
          </CardContent>
        </Card>

        <Card className="h-full">
          <CardHeader className="p-4 border-b">
            <CardTitle className="flex items-center gap-2">
              <Users className="h-4 w-4 text-muted-foreground" />
              Customers
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-3xl font-bold text-primary">
              {overview.total_customers}
            </div>
            <p className="text-sm text-muted-foreground">Total customers</p>
          </CardContent>
        </Card>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-6">
        <Card>
          <CardHeader className="flex items-center justify-between p-4">
            <CardTitle>
              <TrendingUp className="h-4 w-4 text-muted-foreground mr-2" />
              Sales Analytics
            </CardTitle>
          </CardHeader>
          <CardContent>
            <ResponsiveContainer width="100%" height={300}>
              <BarChart data={salesData} margin={{ top: 20, right: 30, left: 0, bottom: 50 }}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="period" stroke="#8884d8" />
                <YAxis stroke="#8884d8" />
                <Tooltip />
                <Legend height={100} />
                <Bar dataKey="total_revenue" fill="#8884d8" />
              </BarChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex items-center justify-between p-4">
            <CardTitle>
              <TrendingUp className="h-4 w-4 text-muted-foreground mr-2" />
              Top Products
            </CardTitle>
          </CardHeader>
          <CardContent>
            <ResponsiveContainer width="100%" height={300}>
              <PieChart data={topProducts} margin={{ top: 20, right: 30, left: 0, bottom: 50 }}>
                <Pie dataKey="revenue" data={topProducts} fill="#8884d8" />
                <Cell r={0.8} fill="#8884d8" />
              </PieChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card>
          <CardHeader className="flex items-center justify-between p-4">
            <CardTitle>
              <Package className="h-4 w-4 text-muted-foreground mr-2" />
              Inventory Analytics
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="grid grid-cols-2 gap-4 text-sm">
              <div>
                <div className="text-primary font-medium">
                  {inventoryData.total_stock_quantity}
                </div>
                <div className="text-muted-foreground">Total Stock</div>
              </div>
              <div>
                <div className="text-primary font-medium">
                  ${inventoryData.inventory_valuation.toLocaleString()}
                </div>
                <div className="text-muted-foreground">Valuation</div>
              </div>
              <div>
                <div className="text-primary font-medium">
                  {inventoryData.low_stock_products}
                </div>
                <div className="text-muted-foreground">Low Stock</div>
              </div>
              <div>
                <div className="text-primary font-medium">
                  {inventoryData.out_of_stock_products}
                </div>
                <div className="text-muted-foreground">Out of Stock</div>
              </div>
            </div>

            {inventoryData.stock_by_warehouse && inventoryData.stock_by_warehouse.length > 0 && (
              <div className="mt-4">
                <div className="text-xs text-muted-foreground mb-2">Stock by Warehouse</div>
                <div className="space-y-1">
                  {inventoryData.stock_by_warehouse.map((w: any, i: number) => (
                    <div key={i} className="flex items-center gap-2">
                      <span
                        className={`w-2 h-2 rounded-full`}
                        style={{ backgroundColor: ["primary", "green", "blue"][i] }}
                      />
                      <span>{w.warehouse_name}: {w.stock}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {inventoryData.fast_moving_products && inventoryData.fast_moving_products.length > 0 && (
              <div className="mt-4">
                <div className="text-xs text-muted-foreground mb-2">Fast Moving</div>
                <div className="space-y-1 text-xs">
                  {inventoryData.fast_moving_products.map((p: any, i: number) => (
                    <div key={i} className="flex items-center gap-1">
                      <span
                        className={`w-2 h-2 rounded-full`}
                        style={{ backgroundColor: "green" }}
                      />
                      <span>{p.product_name}: {p.total_moved}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {inventoryData.slow_moving_products && inventoryData.slow_moving_products.length > 0 && (
              <div className="mt-4">
                <div className="text-xs text-muted-foreground mb-2">Slow Moving</div>
                <div className="space-y-1 text-xs">
                  {inventoryData.slow_moving_products.map((p: any, i: number) => (
                    <div key={i} className="flex items-center gap-1">
                      <span
                        className={`w-2 h-2 rounded-full`}
                        style={{ backgroundColor: "red" }}
                      />
                      <span>{p.product_name}: {p.movement_count}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex items-center justify-between p-4">
            <CardTitle>
              <Clipboard className="h-4 w-4 text-muted-foreground mr-2" />
              Order Analytics
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="grid grid-cols-2 gap-4 text-sm">
              <div>
                <div className="text-primary font-medium">
                  {orderData.total_orders}
                </div>
                <div className="text-muted-foreground">Total Orders</div>
              </div>
              <div>
                <div className="text-primary font-medium">
                  {orderData.pending_orders}
                </div>
                <div className="text-muted-foreground">Pending</div>
              </div>
              <div>
                <div className="text-primary font-medium">
                  {orderData.processing_orders}
                </div>
                <div className="text-muted-foreground">Processing</div>
              </div>
              <div>
                <div className="text-primary font-medium">
                  {orderData.completed_orders}
                </div>
                <div className="text-muted-foreground">Completed</div>
              </div>
              <div>
                <div className="text-primary font-medium">
                  {orderData.cancelled_orders}
                </div>
                <div className="text-muted-foreground">Cancelled</div>
              </div>
            </div>

            {Object.entries(orderData.status_distribution).length > 0 && (
              <div className="mt-4">
                <div className="text-xs text-muted-foreground mb-2">Status Distribution</div>
                <div className="space-y-1">
                  {[
                    { label: "Pending", count: orderData.status_distribution?.pending, color: "yellow" },
                    { label: "Processing", count: orderData.status_distribution?.processing, color: "blue" },
                    { label: "Completed", count: orderData.status_distribution?.completed, color: "green" },
                    { label: "Cancelled", count: orderData.status_distribution?.cancelled, color: "red" },
                  ].map((item: any, i: number) => (
                    <div key={i} className="flex items-center gap-2">
                      <span
                        className={`w-2 h-2 rounded-full`}
                        style={{ backgroundColor: item.color }}
                      />
                      <span>{item.label}: {item.count}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {orderData.recent_orders && orderData.recent_orders.length > 0 && (
              <div className="mt-4">
                <div className="text-xs text-muted-foreground mb-2">Recent Orders</div>
                <div className="overflow-x-auto">
                  <table className="caption-bottom text-sm">
                    <thead>
                      <tr>
                        <th>Order</th>
                        <th>Status</th>
                        <th>Amount</th>
                        <th>Date</th>
                      </tr>
                    </thead>
                    <tbody>
                      {orderData.recent_orders.map((o: any, i: number) => (
                        <tr key={i}>
                          <td>{o.order_number}</td>
                          <td>
                            <Badge
                              variant={o.status === "completed" ? "default" : o.status === "cancelled" ? "destructive" : "default"}
                            >
                              {o.status}
                            </Badge>
                          </td>
                          <td>${o.total_amount?.toFixed(2) || 0}</td>
                          <td>{o.date}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader className="flex items-center justify-between p-4">
          <CardTitle>
            <Clock className="h-4 w-4 text-muted-foreground mr-2" />
            Recent Activities
          </CardTitle>
        </CardHeader>
        <CardContent>
          {recentActivities.length === 0 ? (
            <p className="text-muted-foreground">No recent activities</p>
          ) : (
            <div className="space-y-2 max-h-80 overflow-y-auto">
              {recentActivities.map((activity: any, i: number) => (
                <div
                  key={activity.id}
                  className="flex items-start gap-3 p-3 rounded hover:bg-muted/50 transition-colors"
                >
                  <Clock
                    className="w-6 h-6 text-primary flex items-center justify-center flex-shrink-0"
                  />
                  <div className="flex-1 min-w-0">
                    <p className="font-medium truncate">
                      {activity.description}
                    </p>
                    <p className="text-xs text-muted-foreground">
                      {activity.timestamp}
                    </p>
                  </div>
                  <span
                    className="w-2 h-2 rounded-full flex-shrink-0"
                    style={{ backgroundColor: "primary" }}
                  />
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
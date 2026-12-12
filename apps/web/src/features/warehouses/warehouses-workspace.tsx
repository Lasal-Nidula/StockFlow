"use client";

import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";
import { Pencil, Plus, Search, Trash2 } from "lucide-react";

import { FormError, FormSuccess } from "@/components/auth/form-feedback";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { EmptyState, Field, StatusPill } from "@/features/catalog/shared";
import { toErrorMessage } from "@/lib/api-errors";
import {
  createLocation,
  createWarehouse,
  deactivateWarehouse,
  deleteLocation,
  listLocations,
  listWarehouses,
  updateLocation,
  updateWarehouse,
} from "@/services/warehouses-service";
import type {
  StorageLocation,
  Warehouse,
  WarehouseStatus,
} from "@/types/catalog";

interface WarehousesWorkspaceProps {
  tenantId: string;
  canWrite: boolean;
}

interface WarehouseFormState {
  code: string;
  name: string;
  city: string;
  region: string;
  countryCode: string;
  timezone: string;
  isDefault: boolean;
}

interface LocationFormState {
  code: string;
  name: string;
  zone: string;
  aisle: string;
  rack: string;
  bin: string;
}

const EMPTY_WAREHOUSE_FORM: WarehouseFormState = {
  code: "",
  name: "",
  city: "",
  region: "",
  countryCode: "",
  timezone: "UTC",
  isDefault: false,
};

const EMPTY_LOCATION_FORM: LocationFormState = {
  code: "",
  name: "",
  zone: "",
  aisle: "",
  rack: "",
  bin: "",
};

function warehouseInput(form: WarehouseFormState) {
  return {
    code: form.code.trim(),
    name: form.name.trim(),
    city: form.city.trim() || null,
    region: form.region.trim() || null,
    country_code: form.countryCode.trim().toUpperCase() || null,
    timezone: form.timezone.trim() || "UTC",
    is_default: form.isDefault,
  };
}

function locationInput(form: LocationFormState) {
  return {
    code: form.code.trim(),
    name: form.name.trim(),
    zone: form.zone.trim() || null,
    aisle: form.aisle.trim() || null,
    rack: form.rack.trim() || null,
    bin: form.bin.trim() || null,
  };
}

export function WarehousesWorkspace({ tenantId, canWrite }: WarehousesWorkspaceProps) {
  const [warehouses, setWarehouses] = useState<Warehouse[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [searchInput, setSearchInput] = useState("");
  const [appliedQuery, setAppliedQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState<WarehouseStatus | "">("active");
  const [sort, setSort] = useState("name");

  const [formOpen, setFormOpen] = useState(false);
  const [editingWarehouse, setEditingWarehouse] = useState<Warehouse | null>(null);
  const [form, setForm] = useState<WarehouseFormState>(EMPTY_WAREHOUSE_FORM);
  const [saving, setSaving] = useState(false);

  const [selectedWarehouseId, setSelectedWarehouseId] = useState<string | null>(null);
  const [locations, setLocations] = useState<StorageLocation[]>([]);
  const [locationsLoading, setLocationsLoading] = useState(false);
  const [locationFormOpen, setLocationFormOpen] = useState(false);
  const [editingLocation, setEditingLocation] = useState<StorageLocation | null>(null);
  const [locationForm, setLocationForm] = useState<LocationFormState>(EMPTY_LOCATION_FORM);
  const [savingLocation, setSavingLocation] = useState(false);

  const selectedWarehouse = useMemo(
    () => warehouses.find((warehouse) => warehouse.id === selectedWarehouseId),
    [selectedWarehouseId, warehouses],
  );

  const fetchWarehouses = useCallback(async () => {
    const data = await listWarehouses(tenantId, {
      q: appliedQuery || undefined,
      status: statusFilter || undefined,
      sort,
      order: "asc",
      limit: 100,
    });
    return data.items;
  }, [appliedQuery, sort, statusFilter, tenantId]);

  const loadWarehouses = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setWarehouses(await fetchWarehouses());
    } catch (caught) {
      setError(toErrorMessage(caught, "Unable to load warehouses."));
    } finally {
      setLoading(false);
    }
  }, [fetchWarehouses]);

  useEffect(() => {
    let cancelled = false;
    fetchWarehouses()
      .then((items) => {
        if (!cancelled) {
          setWarehouses(items);
          setError(null);
        }
      })
      .catch((caught: unknown) => {
        if (!cancelled) {
          setError(toErrorMessage(caught, "Unable to load warehouses."));
        }
      })
      .finally(() => {
        if (!cancelled) {
          setLoading(false);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [fetchWarehouses]);

  const loadLocations = useCallback(
    async (warehouseId: string) => {
      setSelectedWarehouseId(warehouseId);
      setLocationsLoading(true);
      setError(null);
      try {
        const data = await listLocations(tenantId, warehouseId, { limit: 100, sort: "code" });
        setLocations(data.items);
      } catch (caught) {
        setError(toErrorMessage(caught, "Unable to load storage locations."));
      } finally {
        setLocationsLoading(false);
      }
    },
    [tenantId],
  );

  function openCreate() {
    setEditingWarehouse(null);
    setForm(EMPTY_WAREHOUSE_FORM);
    setFormOpen(true);
    setNotice(null);
  }

  function openEdit(warehouse: Warehouse) {
    setEditingWarehouse(warehouse);
    setForm({
      code: warehouse.code,
      name: warehouse.name,
      city: warehouse.city ?? "",
      region: warehouse.region ?? "",
      countryCode: warehouse.country_code ?? "",
      timezone: warehouse.timezone,
      isDefault: warehouse.is_default,
    });
    setFormOpen(true);
    setNotice(null);
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      if (editingWarehouse) {
        await updateWarehouse(tenantId, editingWarehouse.id, warehouseInput(form));
        setNotice("Warehouse updated.");
      } else {
        await createWarehouse(tenantId, warehouseInput(form));
        setNotice("Warehouse created.");
      }
      setFormOpen(false);
      setEditingWarehouse(null);
      setForm(EMPTY_WAREHOUSE_FORM);
      await loadWarehouses();
    } catch (caught) {
      setError(toErrorMessage(caught, "Unable to save the warehouse."));
    } finally {
      setSaving(false);
    }
  }

  async function handleDeactivate(warehouse: Warehouse) {
    if (!window.confirm(`Deactivate ${warehouse.name}?`)) {
      return;
    }
    setError(null);
    try {
      await deactivateWarehouse(tenantId, warehouse.id);
      setNotice("Warehouse deactivated.");
      if (selectedWarehouseId === warehouse.id) {
        setSelectedWarehouseId(null);
      }
      await loadWarehouses();
    } catch (caught) {
      setError(toErrorMessage(caught, "Unable to deactivate the warehouse."));
    }
  }

  function openCreateLocation() {
    setEditingLocation(null);
    setLocationForm(EMPTY_LOCATION_FORM);
    setLocationFormOpen(true);
    setNotice(null);
  }

  function openEditLocation(location: StorageLocation) {
    setEditingLocation(location);
    setLocationForm({
      code: location.code,
      name: location.name,
      zone: location.zone ?? "",
      aisle: location.aisle ?? "",
      rack: location.rack ?? "",
      bin: location.bin ?? "",
    });
    setLocationFormOpen(true);
    setNotice(null);
  }

  async function handleLocationSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedWarehouseId) {
      return;
    }
    setSavingLocation(true);
    setError(null);
    setNotice(null);
    try {
      if (editingLocation) {
        await updateLocation(
          tenantId,
          selectedWarehouseId,
          editingLocation.id,
          locationInput(locationForm),
        );
        setNotice("Storage location updated.");
      } else {
        await createLocation(tenantId, selectedWarehouseId, locationInput(locationForm));
        setNotice("Storage location created.");
      }
      setLocationFormOpen(false);
      setEditingLocation(null);
      setLocationForm(EMPTY_LOCATION_FORM);
      await Promise.all([loadWarehouses(), loadLocations(selectedWarehouseId)]);
    } catch (caught) {
      setError(toErrorMessage(caught, "Unable to save the storage location."));
    } finally {
      setSavingLocation(false);
    }
  }

  async function handleDeleteLocation(location: StorageLocation) {
    if (!selectedWarehouseId || !window.confirm(`Delete location ${location.code}?`)) {
      return;
    }
    setError(null);
    try {
      await deleteLocation(tenantId, selectedWarehouseId, location.id);
      setNotice("Storage location deleted.");
      await Promise.all([loadWarehouses(), loadLocations(selectedWarehouseId)]);
    } catch (caught) {
      setError(toErrorMessage(caught, "Unable to delete the storage location."));
    }
  }

  return (
    <div className="grid gap-6">
      {error ? <FormError>{error}</FormError> : null}
      {notice ? <FormSuccess>{notice}</FormSuccess> : null}

      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <CardTitle>Warehouses</CardTitle>
              <CardDescription>
                Each warehouse belongs to this workspace and can contain many
                storage locations.
              </CardDescription>
            </div>
            {canWrite ? (
              <Button onClick={openCreate}>
                <Plus aria-hidden="true" />
                New warehouse
              </Button>
            ) : null}
          </div>
        </CardHeader>
        <CardContent className="grid gap-4">
          <div className="flex flex-wrap items-end gap-2">
            <form
              className="flex min-w-64 flex-1 items-center gap-2"
              onSubmit={(event) => {
                event.preventDefault();
                setAppliedQuery(searchInput.trim());
              }}
            >
              <Input
                aria-label="Search warehouses"
                placeholder="Search by code or name"
                value={searchInput}
                onChange={(event) => setSearchInput(event.target.value)}
              />
              <Button type="submit" variant="outline">
                <Search aria-hidden="true" />
                Search
              </Button>
            </form>
            <select
              aria-label="Filter warehouses by status"
              className="h-9 rounded-lg border border-input bg-transparent px-3 text-sm"
              value={statusFilter}
              onChange={(event) => setStatusFilter(event.target.value as WarehouseStatus | "")}
            >
              <option value="">All statuses</option>
              <option value="active">Active</option>
              <option value="inactive">Inactive</option>
            </select>
            <select
              aria-label="Sort warehouses"
              className="h-9 rounded-lg border border-input bg-transparent px-3 text-sm"
              value={sort}
              onChange={(event) => setSort(event.target.value)}
            >
              <option value="name">Name</option>
              <option value="code">Code</option>
              <option value="created_at">Newest</option>
            </select>
          </div>

          {loading ? (
            <p className="text-sm text-muted-foreground">Loading warehouses...</p>
          ) : warehouses.length === 0 ? (
            <EmptyState
              title="No warehouses yet"
              description="Create a warehouse before adding storage locations."
              action={
                canWrite ? (
                  <Button variant="outline" onClick={openCreate}>
                    Create the first warehouse
                  </Button>
                ) : undefined
              }
            />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full min-w-150 text-sm">
                <thead>
                  <tr className="border-b text-left text-muted-foreground">
                    <th className="py-2 pr-4 font-medium">Code</th>
                    <th className="py-2 pr-4 font-medium">Name</th>
                    <th className="py-2 pr-4 font-medium">Location</th>
                    <th className="py-2 pr-4 font-medium">Locations</th>
                    <th className="py-2 pr-4 font-medium">Status</th>
                    <th className="py-2 text-right font-medium">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {warehouses.map((warehouse) => (
                    <tr key={warehouse.id} className="border-b last:border-0">
                      <td className="py-3 pr-4 font-medium">
                        {warehouse.code}
                        {warehouse.is_default ? (
                          <Badge variant="secondary" className="ml-2">
                            Default
                          </Badge>
                        ) : null}
                      </td>
                      <td className="py-3 pr-4">{warehouse.name}</td>
                      <td className="py-3 pr-4 text-muted-foreground">
                        {[warehouse.city, warehouse.region, warehouse.country_code]
                          .filter(Boolean)
                          .join(", ") || "—"}
                      </td>
                      <td className="py-3 pr-4">{warehouse.location_count}</td>
                      <td className="py-3 pr-4">
                        <StatusPill status={warehouse.status} />
                      </td>
                      <td className="py-3 text-right">
                        <div className="flex justify-end gap-1">
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={() => void loadLocations(warehouse.id)}
                          >
                            Locations
                          </Button>
                          {canWrite ? (
                            <>
                              <Button
                                size="icon-sm"
                                variant="ghost"
                                aria-label={`Edit ${warehouse.name}`}
                                onClick={() => openEdit(warehouse)}
                              >
                                <Pencil aria-hidden="true" />
                              </Button>
                              <Button
                                size="icon-sm"
                                variant="ghost"
                                aria-label={`Deactivate ${warehouse.name}`}
                                onClick={() => void handleDeactivate(warehouse)}
                              >
                                <Trash2 aria-hidden="true" />
                              </Button>
                            </>
                          ) : null}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>

      {formOpen ? (
        <Card>
          <CardHeader>
            <CardTitle>{editingWarehouse ? "Edit warehouse" : "New warehouse"}</CardTitle>
            <CardDescription>Codes are unique within the workspace.</CardDescription>
          </CardHeader>
          <CardContent>
            <form className="grid gap-4 md:grid-cols-3" onSubmit={handleSubmit}>
              <Field label="Code" htmlFor="warehouse-code">
                <Input
                  id="warehouse-code"
                  required
                  maxLength={32}
                  value={form.code}
                  onChange={(event) => setForm({ ...form, code: event.target.value })}
                />
              </Field>
              <Field label="Name" htmlFor="warehouse-name" className="md:col-span-2">
                <Input
                  id="warehouse-name"
                  required
                  maxLength={160}
                  value={form.name}
                  onChange={(event) => setForm({ ...form, name: event.target.value })}
                />
              </Field>
              <Field label="City" htmlFor="warehouse-city">
                <Input
                  id="warehouse-city"
                  value={form.city}
                  onChange={(event) => setForm({ ...form, city: event.target.value })}
                />
              </Field>
              <Field label="Region" htmlFor="warehouse-region">
                <Input
                  id="warehouse-region"
                  value={form.region}
                  onChange={(event) => setForm({ ...form, region: event.target.value })}
                />
              </Field>
              <Field label="Country code" htmlFor="warehouse-country">
                <Input
                  id="warehouse-country"
                  maxLength={2}
                  value={form.countryCode}
                  onChange={(event) => setForm({ ...form, countryCode: event.target.value })}
                />
              </Field>
              <Field label="Timezone" htmlFor="warehouse-timezone">
                <Input
                  id="warehouse-timezone"
                  value={form.timezone}
                  onChange={(event) => setForm({ ...form, timezone: event.target.value })}
                />
              </Field>
              <label className="flex items-center gap-2 text-sm md:col-span-3">
                <input
                  type="checkbox"
                  checked={form.isDefault}
                  onChange={(event) => setForm({ ...form, isDefault: event.target.checked })}
                />
                Default warehouse
              </label>
              <div className="flex gap-2 md:col-span-3">
                <Button type="submit" disabled={saving}>
                  {saving ? "Saving..." : editingWarehouse ? "Save changes" : "Create warehouse"}
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  onClick={() => {
                    setFormOpen(false);
                    setEditingWarehouse(null);
                  }}
                >
                  Cancel
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      ) : null}

      {selectedWarehouseId && selectedWarehouse ? (
        <Card>
          <CardHeader>
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <CardTitle>Locations — {selectedWarehouse.name}</CardTitle>
                <CardDescription>
                  Location codes are unique inside this warehouse.
                </CardDescription>
              </div>
              {canWrite ? (
                <Button onClick={openCreateLocation}>
                  <Plus aria-hidden="true" />
                  New location
                </Button>
              ) : null}
            </div>
          </CardHeader>
          <CardContent className="grid gap-4">
            {locationsLoading ? (
              <p className="text-sm text-muted-foreground">Loading locations...</p>
            ) : locations.length === 0 ? (
              <EmptyState
                title="No storage locations"
                description="Add zones, aisles, racks, or bins for future stock placement."
              />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full min-w-130 text-sm">
                  <thead>
                    <tr className="border-b text-left text-muted-foreground">
                      <th className="py-2 pr-4 font-medium">Code</th>
                      <th className="py-2 pr-4 font-medium">Name</th>
                      <th className="py-2 pr-4 font-medium">Zone</th>
                      <th className="py-2 pr-4 font-medium">Aisle / rack / bin</th>
                      <th className="py-2 pr-4 font-medium">Status</th>
                      <th className="py-2 text-right font-medium">Actions</th>
                    </tr>
                  </thead>
                  <tbody>
                    {locations.map((location) => (
                      <tr key={location.id} className="border-b last:border-0">
                        <td className="py-3 pr-4 font-medium">{location.code}</td>
                        <td className="py-3 pr-4">{location.name}</td>
                        <td className="py-3 pr-4 text-muted-foreground">
                          {location.zone ?? "—"}
                        </td>
                        <td className="py-3 pr-4 text-muted-foreground">
                          {[location.aisle, location.rack, location.bin]
                            .filter(Boolean)
                            .join(" / ") || "—"}
                        </td>
                        <td className="py-3 pr-4">
                          <StatusPill status={location.status} />
                        </td>
                        <td className="py-3 text-right">
                          {canWrite ? (
                            <div className="flex justify-end gap-1">
                              <Button
                                size="icon-sm"
                                variant="ghost"
                                aria-label={`Edit ${location.code}`}
                                onClick={() => openEditLocation(location)}
                              >
                                <Pencil aria-hidden="true" />
                              </Button>
                              <Button
                                size="icon-sm"
                                variant="ghost"
                                aria-label={`Delete ${location.code}`}
                                onClick={() => void handleDeleteLocation(location)}
                              >
                                <Trash2 aria-hidden="true" />
                              </Button>
                            </div>
                          ) : null}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {locationFormOpen ? (
              <form className="grid gap-4 rounded-lg border p-4 md:grid-cols-3" onSubmit={handleLocationSubmit}>
                <Field label="Code" htmlFor="location-code">
                  <Input
                    id="location-code"
                    required
                    maxLength={32}
                    value={locationForm.code}
                    onChange={(event) =>
                      setLocationForm({ ...locationForm, code: event.target.value })
                    }
                  />
                </Field>
                <Field label="Name" htmlFor="location-name" className="md:col-span-2">
                  <Input
                    id="location-name"
                    required
                    maxLength={120}
                    value={locationForm.name}
                    onChange={(event) =>
                      setLocationForm({ ...locationForm, name: event.target.value })
                    }
                  />
                </Field>
                <Field label="Zone" htmlFor="location-zone">
                  <Input
                    id="location-zone"
                    value={locationForm.zone}
                    onChange={(event) =>
                      setLocationForm({ ...locationForm, zone: event.target.value })
                    }
                  />
                </Field>
                <Field label="Aisle" htmlFor="location-aisle">
                  <Input
                    id="location-aisle"
                    value={locationForm.aisle}
                    onChange={(event) =>
                      setLocationForm({ ...locationForm, aisle: event.target.value })
                    }
                  />
                </Field>
                <Field label="Rack" htmlFor="location-rack">
                  <Input
                    id="location-rack"
                    value={locationForm.rack}
                    onChange={(event) =>
                      setLocationForm({ ...locationForm, rack: event.target.value })
                    }
                  />
                </Field>
                <Field label="Bin" htmlFor="location-bin">
                  <Input
                    id="location-bin"
                    value={locationForm.bin}
                    onChange={(event) =>
                      setLocationForm({ ...locationForm, bin: event.target.value })
                    }
                  />
                </Field>
                <div className="flex gap-2 md:col-span-3">
                  <Button type="submit" disabled={savingLocation}>
                    {savingLocation
                      ? "Saving..."
                      : editingLocation
                        ? "Save location"
                        : "Create location"}
                  </Button>
                  <Button
                    type="button"
                    variant="outline"
                    onClick={() => {
                      setLocationFormOpen(false);
                      setEditingLocation(null);
                    }}
                  >
                    Cancel
                  </Button>
                </div>
              </form>
            ) : null}
          </CardContent>
        </Card>
      ) : null}
    </div>
  );
}

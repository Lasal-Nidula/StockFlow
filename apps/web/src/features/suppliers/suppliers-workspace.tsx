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
  archiveSupplier,
  createContact,
  createSupplier,
  deleteContact,
  getSupplier,
  listSuppliers,
  updateContact,
  updateSupplier,
} from "@/services/suppliers-service";
import type {
  Supplier,
  SupplierContact,
  SupplierStatus,
} from "@/types/catalog";

interface SuppliersWorkspaceProps {
  tenantId: string;
  canWrite: boolean;
}

interface SupplierFormState {
  code: string;
  name: string;
  email: string;
  phone: string;
  website: string;
  city: string;
  countryCode: string;
  paymentTerms: string;
  leadTimeDays: string;
  notes: string;
}

interface ContactFormState {
  name: string;
  email: string;
  phone: string;
  title: string;
  isPrimary: boolean;
}

const EMPTY_SUPPLIER_FORM: SupplierFormState = {
  code: "",
  name: "",
  email: "",
  phone: "",
  website: "",
  city: "",
  countryCode: "",
  paymentTerms: "",
  leadTimeDays: "0",
  notes: "",
};

const EMPTY_CONTACT_FORM: ContactFormState = {
  name: "",
  email: "",
  phone: "",
  title: "",
  isPrimary: false,
};

function supplierInput(form: SupplierFormState) {
  return {
    code: form.code.trim(),
    name: form.name.trim(),
    email: form.email.trim().toLowerCase() || null,
    phone: form.phone.trim() || null,
    website: form.website.trim() || null,
    city: form.city.trim() || null,
    country_code: form.countryCode.trim().toUpperCase() || null,
    payment_terms: form.paymentTerms.trim() || null,
    lead_time_days: Math.max(0, Math.round(Number(form.leadTimeDays || "0"))),
    notes: form.notes.trim() || null,
  };
}

function contactInput(form: ContactFormState) {
  return {
    name: form.name.trim(),
    email: form.email.trim().toLowerCase() || null,
    phone: form.phone.trim() || null,
    title: form.title.trim() || null,
    is_primary: form.isPrimary,
  };
}

export function SuppliersWorkspace({ tenantId, canWrite }: SuppliersWorkspaceProps) {
  const [suppliers, setSuppliers] = useState<Supplier[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [searchInput, setSearchInput] = useState("");
  const [appliedQuery, setAppliedQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState<SupplierStatus | "">("active");
  const [sort, setSort] = useState("name");

  const [formOpen, setFormOpen] = useState(false);
  const [editingSupplier, setEditingSupplier] = useState<Supplier | null>(null);
  const [form, setForm] = useState<SupplierFormState>(EMPTY_SUPPLIER_FORM);
  const [saving, setSaving] = useState(false);

  const [selectedSupplierId, setSelectedSupplierId] = useState<string | null>(null);
  const [contacts, setContacts] = useState<SupplierContact[]>([]);
  const [contactsLoading, setContactsLoading] = useState(false);
  const [contactFormOpen, setContactFormOpen] = useState(false);
  const [editingContact, setEditingContact] = useState<SupplierContact | null>(null);
  const [contactForm, setContactForm] = useState<ContactFormState>(EMPTY_CONTACT_FORM);
  const [savingContact, setSavingContact] = useState(false);

  const selectedSupplier = useMemo(
    () => suppliers.find((supplier) => supplier.id === selectedSupplierId),
    [selectedSupplierId, suppliers],
  );

  const fetchSuppliers = useCallback(async () => {
    const data = await listSuppliers(tenantId, {
      q: appliedQuery || undefined,
      status: statusFilter || undefined,
      sort,
      order: "asc",
      limit: 100,
    });
    return data.items;
  }, [appliedQuery, sort, statusFilter, tenantId]);

  const loadSuppliers = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setSuppliers(await fetchSuppliers());
    } catch (caught) {
      setError(toErrorMessage(caught, "Unable to load suppliers."));
    } finally {
      setLoading(false);
    }
  }, [fetchSuppliers]);

  useEffect(() => {
    let cancelled = false;
    fetchSuppliers()
      .then((items) => {
        if (!cancelled) {
          setSuppliers(items);
          setError(null);
        }
      })
      .catch((caught: unknown) => {
        if (!cancelled) {
          setError(toErrorMessage(caught, "Unable to load suppliers."));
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
  }, [fetchSuppliers]);

  const loadContacts = useCallback(
    async (supplierId: string) => {
      setSelectedSupplierId(supplierId);
      setContactsLoading(true);
      setError(null);
      try {
        const detail = await getSupplier(tenantId, supplierId);
        setContacts(detail.contacts);
      } catch (caught) {
        setError(toErrorMessage(caught, "Unable to load supplier contacts."));
      } finally {
        setContactsLoading(false);
      }
    },
    [tenantId],
  );

  function openCreate() {
    setEditingSupplier(null);
    setForm(EMPTY_SUPPLIER_FORM);
    setFormOpen(true);
    setNotice(null);
  }

  function openEdit(supplier: Supplier) {
    setEditingSupplier(supplier);
    setForm({
      code: supplier.code,
      name: supplier.name,
      email: supplier.email ?? "",
      phone: supplier.phone ?? "",
      website: supplier.website ?? "",
      city: supplier.city ?? "",
      countryCode: supplier.country_code ?? "",
      paymentTerms: supplier.payment_terms ?? "",
      leadTimeDays: String(supplier.lead_time_days),
      notes: supplier.notes ?? "",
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
      if (editingSupplier) {
        await updateSupplier(tenantId, editingSupplier.id, supplierInput(form));
        setNotice("Supplier updated.");
      } else {
        await createSupplier(tenantId, supplierInput(form));
        setNotice("Supplier created. Add a contact next.");
      }
      setFormOpen(false);
      setEditingSupplier(null);
      setForm(EMPTY_SUPPLIER_FORM);
      await loadSuppliers();
    } catch (caught) {
      setError(toErrorMessage(caught, "Unable to save the supplier."));
    } finally {
      setSaving(false);
    }
  }

  async function handleArchive(supplier: Supplier) {
    if (!window.confirm(`Archive ${supplier.name}?`)) {
      return;
    }
    setError(null);
    try {
      await archiveSupplier(tenantId, supplier.id);
      setNotice("Supplier archived.");
      if (selectedSupplierId === supplier.id) {
        setSelectedSupplierId(null);
      }
      await loadSuppliers();
    } catch (caught) {
      setError(toErrorMessage(caught, "Unable to archive the supplier."));
    }
  }

  function openCreateContact() {
    setEditingContact(null);
    setContactForm({ ...EMPTY_CONTACT_FORM, isPrimary: contacts.length === 0 });
    setContactFormOpen(true);
    setNotice(null);
  }

  function openEditContact(contact: SupplierContact) {
    setEditingContact(contact);
    setContactForm({
      name: contact.name,
      email: contact.email ?? "",
      phone: contact.phone ?? "",
      title: contact.title ?? "",
      isPrimary: contact.is_primary,
    });
    setContactFormOpen(true);
    setNotice(null);
  }

  async function handleContactSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedSupplierId) {
      return;
    }
    setSavingContact(true);
    setError(null);
    setNotice(null);
    try {
      if (editingContact) {
        await updateContact(
          tenantId,
          selectedSupplierId,
          editingContact.id,
          contactInput(contactForm),
        );
        setNotice("Contact updated.");
      } else {
        await createContact(tenantId, selectedSupplierId, contactInput(contactForm));
        setNotice("Contact created.");
      }
      setContactFormOpen(false);
      setEditingContact(null);
      setContactForm(EMPTY_CONTACT_FORM);
      await Promise.all([loadSuppliers(), loadContacts(selectedSupplierId)]);
    } catch (caught) {
      setError(toErrorMessage(caught, "Unable to save the contact."));
    } finally {
      setSavingContact(false);
    }
  }

  async function handleDeleteContact(contact: SupplierContact) {
    if (!selectedSupplierId || !window.confirm(`Delete contact ${contact.name}?`)) {
      return;
    }
    setError(null);
    try {
      await deleteContact(tenantId, selectedSupplierId, contact.id);
      setNotice("Contact deleted.");
      await Promise.all([loadSuppliers(), loadContacts(selectedSupplierId)]);
    } catch (caught) {
      setError(toErrorMessage(caught, "Unable to delete the contact."));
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
              <CardTitle>Suppliers</CardTitle>
              <CardDescription>
                Suppliers will back purchase orders. Codes and contacts stay
                inside this workspace.
              </CardDescription>
            </div>
            {canWrite ? (
              <Button onClick={openCreate}>
                <Plus aria-hidden="true" />
                New supplier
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
                aria-label="Search suppliers"
                placeholder="Search by code, name, or email"
                value={searchInput}
                onChange={(event) => setSearchInput(event.target.value)}
              />
              <Button type="submit" variant="outline">
                <Search aria-hidden="true" />
                Search
              </Button>
            </form>
            <select
              aria-label="Filter suppliers by status"
              className="h-9 rounded-lg border border-input bg-transparent px-3 text-sm"
              value={statusFilter}
              onChange={(event) => setStatusFilter(event.target.value as SupplierStatus | "")}
            >
              <option value="">All statuses</option>
              <option value="active">Active</option>
              <option value="inactive">Inactive</option>
              <option value="archived">Archived</option>
            </select>
            <select
              aria-label="Sort suppliers"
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
            <p className="text-sm text-muted-foreground">Loading suppliers...</p>
          ) : suppliers.length === 0 ? (
            <EmptyState
              title="No suppliers yet"
              description="Create a supplier and add at least one contact for purchasing."
              action={
                canWrite ? (
                  <Button variant="outline" onClick={openCreate}>
                    Create the first supplier
                  </Button>
                ) : undefined
              }
            />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full min-w-160 text-sm">
                <thead>
                  <tr className="border-b text-left text-muted-foreground">
                    <th className="py-2 pr-4 font-medium">Code</th>
                    <th className="py-2 pr-4 font-medium">Name</th>
                    <th className="py-2 pr-4 font-medium">Email</th>
                    <th className="py-2 pr-4 font-medium">Lead time</th>
                    <th className="py-2 pr-4 font-medium">Contacts</th>
                    <th className="py-2 pr-4 font-medium">Status</th>
                    <th className="py-2 text-right font-medium">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {suppliers.map((supplier) => (
                    <tr key={supplier.id} className="border-b last:border-0">
                      <td className="py-3 pr-4 font-medium">{supplier.code}</td>
                      <td className="py-3 pr-4">{supplier.name}</td>
                      <td className="py-3 pr-4 text-muted-foreground">
                        {supplier.email ?? "—"}
                      </td>
                      <td className="py-3 pr-4 text-muted-foreground">
                        {supplier.lead_time_days} day{supplier.lead_time_days === 1 ? "" : "s"}
                      </td>
                      <td className="py-3 pr-4">{supplier.contact_count}</td>
                      <td className="py-3 pr-4">
                        <StatusPill status={supplier.status} />
                      </td>
                      <td className="py-3 text-right">
                        <div className="flex justify-end gap-1">
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={() => void loadContacts(supplier.id)}
                          >
                            Contacts
                          </Button>
                          {canWrite ? (
                            <>
                              <Button
                                size="icon-sm"
                                variant="ghost"
                                aria-label={`Edit ${supplier.name}`}
                                onClick={() => openEdit(supplier)}
                              >
                                <Pencil aria-hidden="true" />
                              </Button>
                              <Button
                                size="icon-sm"
                                variant="ghost"
                                aria-label={`Archive ${supplier.name}`}
                                onClick={() => void handleArchive(supplier)}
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
            <CardTitle>{editingSupplier ? "Edit supplier" : "New supplier"}</CardTitle>
            <CardDescription>
              Codes are unique within the workspace. The first contact becomes
              primary automatically.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form className="grid gap-4 md:grid-cols-3" onSubmit={handleSubmit}>
              <Field label="Code" htmlFor="supplier-code">
                <Input
                  id="supplier-code"
                  required
                  maxLength={32}
                  value={form.code}
                  onChange={(event) => setForm({ ...form, code: event.target.value })}
                />
              </Field>
              <Field label="Name" htmlFor="supplier-name" className="md:col-span-2">
                <Input
                  id="supplier-name"
                  required
                  maxLength={200}
                  value={form.name}
                  onChange={(event) => setForm({ ...form, name: event.target.value })}
                />
              </Field>
              <Field label="Email" htmlFor="supplier-email">
                <Input
                  id="supplier-email"
                  type="email"
                  maxLength={320}
                  value={form.email}
                  onChange={(event) => setForm({ ...form, email: event.target.value })}
                />
              </Field>
              <Field label="Phone" htmlFor="supplier-phone">
                <Input
                  id="supplier-phone"
                  maxLength={40}
                  value={form.phone}
                  onChange={(event) => setForm({ ...form, phone: event.target.value })}
                />
              </Field>
              <Field label="Website" htmlFor="supplier-website">
                <Input
                  id="supplier-website"
                  maxLength={255}
                  value={form.website}
                  onChange={(event) => setForm({ ...form, website: event.target.value })}
                />
              </Field>
              <Field label="City" htmlFor="supplier-city">
                <Input
                  id="supplier-city"
                  value={form.city}
                  onChange={(event) => setForm({ ...form, city: event.target.value })}
                />
              </Field>
              <Field label="Country code" htmlFor="supplier-country">
                <Input
                  id="supplier-country"
                  maxLength={2}
                  value={form.countryCode}
                  onChange={(event) => setForm({ ...form, countryCode: event.target.value })}
                />
              </Field>
              <Field label="Lead time (days)" htmlFor="supplier-lead-time">
                <Input
                  id="supplier-lead-time"
                  type="number"
                  min="0"
                  value={form.leadTimeDays}
                  onChange={(event) => setForm({ ...form, leadTimeDays: event.target.value })}
                />
              </Field>
              <Field label="Payment terms" htmlFor="supplier-terms" className="md:col-span-2">
                <Input
                  id="supplier-terms"
                  maxLength={120}
                  value={form.paymentTerms}
                  onChange={(event) => setForm({ ...form, paymentTerms: event.target.value })}
                />
              </Field>
              <Field label="Notes" htmlFor="supplier-notes" className="md:col-span-3">
                <textarea
                  id="supplier-notes"
                  className="min-h-20 w-full rounded-lg border border-input bg-transparent px-3 py-2 text-sm"
                  value={form.notes}
                  onChange={(event) => setForm({ ...form, notes: event.target.value })}
                />
              </Field>
              <div className="flex gap-2 md:col-span-3">
                <Button type="submit" disabled={saving}>
                  {saving ? "Saving..." : editingSupplier ? "Save changes" : "Create supplier"}
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  onClick={() => {
                    setFormOpen(false);
                    setEditingSupplier(null);
                  }}
                >
                  Cancel
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      ) : null}

      {selectedSupplierId && selectedSupplier ? (
        <Card>
          <CardHeader>
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <CardTitle>Contacts — {selectedSupplier.name}</CardTitle>
                <CardDescription>
                  One contact per supplier is marked primary for purchasing.
                </CardDescription>
              </div>
              {canWrite ? (
                <Button onClick={openCreateContact}>
                  <Plus aria-hidden="true" />
                  New contact
                </Button>
              ) : null}
            </div>
          </CardHeader>
          <CardContent className="grid gap-4">
            {contactsLoading ? (
              <p className="text-sm text-muted-foreground">Loading contacts...</p>
            ) : contacts.length === 0 ? (
              <EmptyState
                title="No contacts"
                description="Add a name and email so purchase orders have someone to address."
              />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full min-w-130 text-sm">
                  <thead>
                    <tr className="border-b text-left text-muted-foreground">
                      <th className="py-2 pr-4 font-medium">Name</th>
                      <th className="py-2 pr-4 font-medium">Title</th>
                      <th className="py-2 pr-4 font-medium">Email</th>
                      <th className="py-2 pr-4 font-medium">Phone</th>
                      <th className="py-2 pr-4 font-medium">Primary</th>
                      <th className="py-2 text-right font-medium">Actions</th>
                    </tr>
                  </thead>
                  <tbody>
                    {contacts.map((contact) => (
                      <tr key={contact.id} className="border-b last:border-0">
                        <td className="py-3 pr-4 font-medium">{contact.name}</td>
                        <td className="py-3 pr-4 text-muted-foreground">
                          {contact.title ?? "—"}
                        </td>
                        <td className="py-3 pr-4">{contact.email ?? "—"}</td>
                        <td className="py-3 pr-4 text-muted-foreground">
                          {contact.phone ?? "—"}
                        </td>
                        <td className="py-3 pr-4">
                          {contact.is_primary ? (
                            <Badge variant="secondary">Primary</Badge>
                          ) : (
                            "—"
                          )}
                        </td>
                        <td className="py-3 text-right">
                          {canWrite ? (
                            <div className="flex justify-end gap-1">
                              <Button
                                size="icon-sm"
                                variant="ghost"
                                aria-label={`Edit ${contact.name}`}
                                onClick={() => openEditContact(contact)}
                              >
                                <Pencil aria-hidden="true" />
                              </Button>
                              <Button
                                size="icon-sm"
                                variant="ghost"
                                aria-label={`Delete ${contact.name}`}
                                onClick={() => void handleDeleteContact(contact)}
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

            {contactFormOpen ? (
              <form
                className="grid gap-4 rounded-lg border p-4 md:grid-cols-2"
                onSubmit={handleContactSubmit}
              >
                <Field label="Name" htmlFor="contact-name">
                  <Input
                    id="contact-name"
                    required
                    maxLength={120}
                    value={contactForm.name}
                    onChange={(event) =>
                      setContactForm({ ...contactForm, name: event.target.value })
                    }
                  />
                </Field>
                <Field label="Title" htmlFor="contact-title">
                  <Input
                    id="contact-title"
                    maxLength={120}
                    value={contactForm.title}
                    onChange={(event) =>
                      setContactForm({ ...contactForm, title: event.target.value })
                    }
                  />
                </Field>
                <Field label="Email" htmlFor="contact-email">
                  <Input
                    id="contact-email"
                    type="email"
                    value={contactForm.email}
                    onChange={(event) =>
                      setContactForm({ ...contactForm, email: event.target.value })
                    }
                  />
                </Field>
                <Field label="Phone" htmlFor="contact-phone">
                  <Input
                    id="contact-phone"
                    maxLength={40}
                    value={contactForm.phone}
                    onChange={(event) =>
                      setContactForm({ ...contactForm, phone: event.target.value })
                    }
                  />
                </Field>
                <label className="flex items-center gap-2 text-sm md:col-span-2">
                  <input
                    type="checkbox"
                    checked={contactForm.isPrimary}
                    onChange={(event) =>
                      setContactForm({ ...contactForm, isPrimary: event.target.checked })
                    }
                  />
                  Primary contact
                </label>
                <div className="flex gap-2 md:col-span-2">
                  <Button type="submit" disabled={savingContact}>
                    {savingContact
                      ? "Saving..."
                      : editingContact
                        ? "Save contact"
                        : "Create contact"}
                  </Button>
                  <Button
                    type="button"
                    variant="outline"
                    onClick={() => {
                      setContactFormOpen(false);
                      setEditingContact(null);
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

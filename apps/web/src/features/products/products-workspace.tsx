"use client";

import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";
import { Pencil, Plus, Search, Trash2 } from "lucide-react";

import { FormError, FormSuccess } from "@/components/auth/form-feedback";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import {
  EmptyState,
  Field,
  StatusPill,
  formatMoney,
} from "@/features/catalog/shared";
import { toErrorMessage } from "@/lib/api-errors";
import {
  archiveProduct,
  archiveVariant,
  createCategory,
  createProduct,
  createUnit,
  createVariant,
  deleteCategory,
  deleteUnit,
  getProduct,
  listCategories,
  listProducts,
  listUnits,
  updateProduct,
  updateVariant,
} from "@/services/products-service";
import type {
  Category,
  Product,
  ProductStatus,
  ProductVariant,
  UnitOfMeasure,
} from "@/types/catalog";

interface ProductsWorkspaceProps {
  tenantId: string;
  canWrite: boolean;
}

interface ProductFormState {
  name: string;
  description: string;
  categoryId: string;
  unitId: string;
}

interface VariantFormState {
  sku: string;
  name: string;
  barcode: string;
  price: string;
  cost: string;
  currency: string;
  isDefault: boolean;
}

const EMPTY_PRODUCT_FORM: ProductFormState = {
  name: "",
  description: "",
  categoryId: "",
  unitId: "",
};

const EMPTY_VARIANT_FORM: VariantFormState = {
  sku: "",
  name: "",
  barcode: "",
  price: "0.00",
  cost: "0.00",
  currency: "USD",
  isDefault: false,
};

function productInput(form: ProductFormState) {
  return {
    name: form.name.trim(),
    description: form.description.trim(),
    category_id: form.categoryId || null,
    unit_of_measure_id: form.unitId || null,
  };
}

function variantInput(form: VariantFormState) {
  return {
    sku: form.sku.trim(),
    name: form.name.trim(),
    barcode: form.barcode.trim() || null,
    price_minor: Math.max(0, Math.round(Number(form.price || "0") * 100)),
    cost_minor: Math.max(0, Math.round(Number(form.cost || "0") * 100)),
    currency: form.currency.trim().toUpperCase(),
    is_default: form.isDefault,
  };
}

export function ProductsWorkspace({ tenantId, canWrite }: ProductsWorkspaceProps) {
  const [products, setProducts] = useState<Product[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);
  const [units, setUnits] = useState<UnitOfMeasure[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [searchInput, setSearchInput] = useState("");
  const [appliedQuery, setAppliedQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState<ProductStatus | "">("active");
  const [sort, setSort] = useState("name");

  const [productFormOpen, setProductFormOpen] = useState(false);
  const [editingProduct, setEditingProduct] = useState<Product | null>(null);
  const [productForm, setProductForm] = useState<ProductFormState>(EMPTY_PRODUCT_FORM);
  const [savingProduct, setSavingProduct] = useState(false);

  const [selectedProductId, setSelectedProductId] = useState<string | null>(null);
  const [variants, setVariants] = useState<ProductVariant[]>([]);
  const [variantsLoading, setVariantsLoading] = useState(false);
  const [variantFormOpen, setVariantFormOpen] = useState(false);
  const [editingVariant, setEditingVariant] = useState<ProductVariant | null>(null);
  const [variantForm, setVariantForm] = useState<VariantFormState>(EMPTY_VARIANT_FORM);
  const [savingVariant, setSavingVariant] = useState(false);

  const [newCategoryName, setNewCategoryName] = useState("");
  const [newCategorySlug, setNewCategorySlug] = useState("");
  const [newUnitCode, setNewUnitCode] = useState("");
  const [newUnitName, setNewUnitName] = useState("");
  const [savingReference, setSavingReference] = useState(false);

  const categoryNames = useMemo(
    () => new Map(categories.map((category) => [category.id, category.name])),
    [categories],
  );
  const unitNames = useMemo(
    () => new Map(units.map((unit) => [unit.id, `${unit.code} — ${unit.name}`])),
    [units],
  );
  const selectedProduct = products.find((product) => product.id === selectedProductId);

  const fetchProducts = useCallback(async () => {
    const data = await listProducts(tenantId, {
      q: appliedQuery || undefined,
      status: statusFilter || undefined,
      sort,
      order: "asc",
      limit: 100,
    });
    return data.items;
  }, [appliedQuery, sort, statusFilter, tenantId]);

  const loadProducts = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setProducts(await fetchProducts());
    } catch (caught) {
      setError(toErrorMessage(caught, "Unable to load products."));
    } finally {
      setLoading(false);
    }
  }, [fetchProducts]);

  const fetchReferences = useCallback(async () => {
    const [categoryData, unitData] = await Promise.all([
      listCategories(tenantId, { status: "active", limit: 100, sort: "name" }),
      listUnits(tenantId, { is_active: true, limit: 100, sort: "code" }),
    ]);
    return { categories: categoryData.items, units: unitData.items };
  }, [tenantId]);

  const loadReferences = useCallback(async () => {
    try {
      const data = await fetchReferences();
      setCategories(data.categories);
      setUnits(data.units);
    } catch (caught) {
      setError(toErrorMessage(caught, "Unable to load catalogue settings."));
    }
  }, [fetchReferences]);

  useEffect(() => {
    let cancelled = false;
    fetchProducts()
      .then((items) => {
        if (!cancelled) {
          setProducts(items);
          setError(null);
        }
      })
      .catch((caught: unknown) => {
        if (!cancelled) {
          setError(toErrorMessage(caught, "Unable to load products."));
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
  }, [fetchProducts]);

  useEffect(() => {
    let cancelled = false;
    fetchReferences()
      .then((data) => {
        if (!cancelled) {
          setCategories(data.categories);
          setUnits(data.units);
        }
      })
      .catch((caught: unknown) => {
        if (!cancelled) {
          setError(toErrorMessage(caught, "Unable to load catalogue settings."));
        }
      });
    return () => {
      cancelled = true;
    };
  }, [fetchReferences]);

  const loadVariants = useCallback(
    async (productId: string) => {
      setSelectedProductId(productId);
      setVariantsLoading(true);
      setError(null);
      try {
        const detail = await getProduct(tenantId, productId);
        setVariants(detail.variants);
      } catch (caught) {
        setError(toErrorMessage(caught, "Unable to load product variants."));
      } finally {
        setVariantsLoading(false);
      }
    },
    [tenantId],
  );

  function openCreateProduct() {
    setEditingProduct(null);
    setProductForm(EMPTY_PRODUCT_FORM);
    setProductFormOpen(true);
    setNotice(null);
  }

  function openEditProduct(product: Product) {
    setEditingProduct(product);
    setProductForm({
      name: product.name,
      description: product.description ?? "",
      categoryId: product.category_id ?? "",
      unitId: product.unit_of_measure_id ?? "",
    });
    setProductFormOpen(true);
    setNotice(null);
  }

  async function handleProductSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSavingProduct(true);
    setError(null);
    setNotice(null);
    try {
      if (editingProduct) {
        await updateProduct(tenantId, editingProduct.id, productInput(productForm));
        setNotice("Product updated.");
      } else {
        await createProduct(tenantId, productInput(productForm));
        setNotice("Product created. Add a variant next.");
      }
      setProductFormOpen(false);
      setEditingProduct(null);
      setProductForm(EMPTY_PRODUCT_FORM);
      await loadProducts();
    } catch (caught) {
      setError(toErrorMessage(caught, "Unable to save the product."));
    } finally {
      setSavingProduct(false);
    }
  }

  async function handleArchiveProduct(product: Product) {
    if (!window.confirm(`Archive ${product.name}? Its variants will be archived too.`)) {
      return;
    }
    setError(null);
    try {
      await archiveProduct(tenantId, product.id);
      setNotice("Product archived.");
      if (selectedProductId === product.id) {
        setSelectedProductId(null);
      }
      await loadProducts();
    } catch (caught) {
      setError(toErrorMessage(caught, "Unable to archive the product."));
    }
  }

  function openCreateVariant() {
    setEditingVariant(null);
    setVariantForm({
      ...EMPTY_VARIANT_FORM,
      isDefault: variants.length === 0,
    });
    setVariantFormOpen(true);
    setNotice(null);
  }

  function openEditVariant(variant: ProductVariant) {
    setEditingVariant(variant);
    setVariantForm({
      sku: variant.sku,
      name: variant.name,
      barcode: variant.barcode ?? "",
      price: (variant.price_minor / 100).toFixed(2),
      cost: (variant.cost_minor / 100).toFixed(2),
      currency: variant.currency,
      isDefault: variant.is_default,
    });
    setVariantFormOpen(true);
    setNotice(null);
  }

  async function handleVariantSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedProductId) {
      return;
    }
    setSavingVariant(true);
    setError(null);
    setNotice(null);
    try {
      if (editingVariant) {
        await updateVariant(tenantId, selectedProductId, editingVariant.id, variantInput(variantForm));
        setNotice("Variant updated.");
      } else {
        await createVariant(tenantId, selectedProductId, variantInput(variantForm));
        setNotice("Variant created.");
      }
      setVariantFormOpen(false);
      setEditingVariant(null);
      setVariantForm(EMPTY_VARIANT_FORM);
      await Promise.all([loadProducts(), loadVariants(selectedProductId)]);
    } catch (caught) {
      setError(toErrorMessage(caught, "Unable to save the variant."));
    } finally {
      setSavingVariant(false);
    }
  }

  async function handleArchiveVariant(variant: ProductVariant) {
    if (!selectedProductId || !window.confirm(`Archive ${variant.sku}?`)) {
      return;
    }
    setError(null);
    try {
      await archiveVariant(tenantId, selectedProductId, variant.id);
      setNotice("Variant archived.");
      await Promise.all([loadProducts(), loadVariants(selectedProductId)]);
    } catch (caught) {
      setError(toErrorMessage(caught, "Unable to archive the variant."));
    }
  }

  async function handleCreateCategory(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSavingReference(true);
    setError(null);
    try {
      await createCategory(tenantId, {
        name: newCategoryName.trim(),
        slug: newCategorySlug.trim() || undefined,
      });
      setNewCategoryName("");
      setNewCategorySlug("");
      setNotice("Category created.");
      await loadReferences();
    } catch (caught) {
      setError(toErrorMessage(caught, "Unable to create the category."));
    } finally {
      setSavingReference(false);
    }
  }

  async function handleDeleteCategory(category: Category) {
    if (!window.confirm(`Delete ${category.name}?`)) {
      return;
    }
    setError(null);
    try {
      await deleteCategory(tenantId, category.id);
      setNotice("Category deleted.");
      await loadReferences();
    } catch (caught) {
      setError(toErrorMessage(caught, "Unable to delete the category."));
    }
  }

  async function handleCreateUnit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSavingReference(true);
    setError(null);
    try {
      await createUnit(tenantId, {
        code: newUnitCode.trim(),
        name: newUnitName.trim(),
      });
      setNewUnitCode("");
      setNewUnitName("");
      setNotice("Unit created.");
      await loadReferences();
    } catch (caught) {
      setError(toErrorMessage(caught, "Unable to create the unit."));
    } finally {
      setSavingReference(false);
    }
  }

  async function handleDeleteUnit(unit: UnitOfMeasure) {
    if (!window.confirm(`Delete unit ${unit.code}?`)) {
      return;
    }
    setError(null);
    try {
      await deleteUnit(tenantId, unit.id);
      setNotice("Unit deleted.");
      await loadReferences();
    } catch (caught) {
      setError(toErrorMessage(caught, "Unable to delete the unit."));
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
              <CardTitle>Product catalogue</CardTitle>
              <CardDescription>
                Products hold shared identity; variants carry SKU, pricing, and
                stockable attributes.
              </CardDescription>
            </div>
            {canWrite ? (
              <Button onClick={openCreateProduct}>
                <Plus aria-hidden="true" />
                New product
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
                aria-label="Search products"
                placeholder="Search by product name"
                value={searchInput}
                onChange={(event) => setSearchInput(event.target.value)}
              />
              <Button type="submit" variant="outline">
                <Search aria-hidden="true" />
                Search
              </Button>
            </form>
            <select
              aria-label="Filter by status"
              className="h-9 rounded-lg border border-input bg-transparent px-3 text-sm"
              value={statusFilter}
              onChange={(event) => setStatusFilter(event.target.value as ProductStatus | "")}
            >
              <option value="">All statuses</option>
              <option value="active">Active</option>
              <option value="archived">Archived</option>
            </select>
            <select
              aria-label="Sort products"
              className="h-9 rounded-lg border border-input bg-transparent px-3 text-sm"
              value={sort}
              onChange={(event) => setSort(event.target.value)}
            >
              <option value="name">Name</option>
              <option value="created_at">Newest</option>
              <option value="updated_at">Recently updated</option>
            </select>
          </div>

          {loading ? (
            <p className="text-sm text-muted-foreground">Loading products...</p>
          ) : products.length === 0 ? (
            <EmptyState
              title="No products yet"
              description="Create a product, then add at least one variant with a unique SKU."
              action={
                canWrite ? (
                  <Button variant="outline" onClick={openCreateProduct}>
                    Create the first product
                  </Button>
                ) : undefined
              }
            />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full min-w-160 text-sm">
                <thead>
                  <tr className="border-b text-left text-muted-foreground">
                    <th className="py-2 pr-4 font-medium">Product</th>
                    <th className="py-2 pr-4 font-medium">Category</th>
                    <th className="py-2 pr-4 font-medium">Unit</th>
                    <th className="py-2 pr-4 font-medium">Variants</th>
                    <th className="py-2 pr-4 font-medium">Status</th>
                    <th className="py-2 text-right font-medium">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {products.map((product) => (
                    <tr key={product.id} className="border-b last:border-0">
                      <td className="py-3 pr-4">
                        <p className="font-medium">{product.name}</p>
                        {product.description ? (
                          <p className="max-w-64 truncate text-xs text-muted-foreground">
                            {product.description}
                          </p>
                        ) : null}
                      </td>
                      <td className="py-3 pr-4 text-muted-foreground">
                        {product.category_id ? categoryNames.get(product.category_id) ?? "—" : "—"}
                      </td>
                      <td className="py-3 pr-4 text-muted-foreground">
                        {product.unit_of_measure_id
                          ? unitNames.get(product.unit_of_measure_id) ?? "—"
                          : "—"}
                      </td>
                      <td className="py-3 pr-4">{product.variant_count}</td>
                      <td className="py-3 pr-4">
                        <StatusPill status={product.status} />
                      </td>
                      <td className="py-3 text-right">
                        <div className="flex justify-end gap-1">
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={() => void loadVariants(product.id)}
                          >
                            Variants
                          </Button>
                          {canWrite ? (
                            <>
                              <Button
                                size="icon-sm"
                                variant="ghost"
                                aria-label={`Edit ${product.name}`}
                                onClick={() => openEditProduct(product)}
                              >
                                <Pencil aria-hidden="true" />
                              </Button>
                              <Button
                                size="icon-sm"
                                variant="ghost"
                                aria-label={`Archive ${product.name}`}
                                onClick={() => void handleArchiveProduct(product)}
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

      {productFormOpen ? (
        <Card>
          <CardHeader>
            <CardTitle>{editingProduct ? "Edit product" : "New product"}</CardTitle>
            <CardDescription>
              Product details are shared by all of its variants.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form className="grid gap-4 md:grid-cols-2" onSubmit={handleProductSubmit}>
              <Field label="Name" htmlFor="product-name">
                <Input
                  id="product-name"
                  required
                  maxLength={200}
                  value={productForm.name}
                  onChange={(event) =>
                    setProductForm({ ...productForm, name: event.target.value })
                  }
                />
              </Field>
              <Field label="Category" htmlFor="product-category">
                <select
                  id="product-category"
                  className="h-9 rounded-lg border border-input bg-transparent px-3 text-sm"
                  value={productForm.categoryId}
                  onChange={(event) =>
                    setProductForm({ ...productForm, categoryId: event.target.value })
                  }
                >
                  <option value="">No category</option>
                  {categories.map((category) => (
                    <option key={category.id} value={category.id}>
                      {category.name}
                    </option>
                  ))}
                </select>
              </Field>
              <Field label="Unit of measure" htmlFor="product-unit">
                <select
                  id="product-unit"
                  className="h-9 rounded-lg border border-input bg-transparent px-3 text-sm"
                  value={productForm.unitId}
                  onChange={(event) =>
                    setProductForm({ ...productForm, unitId: event.target.value })
                  }
                >
                  <option value="">No unit</option>
                  {units.map((unit) => (
                    <option key={unit.id} value={unit.id}>
                      {unit.code} — {unit.name}
                    </option>
                  ))}
                </select>
              </Field>
              <Field label="Description" htmlFor="product-description" className="md:col-span-2">
                <textarea
                  id="product-description"
                  className="min-h-20 w-full rounded-lg border border-input bg-transparent px-3 py-2 text-sm"
                  maxLength={8000}
                  value={productForm.description}
                  onChange={(event) =>
                    setProductForm({ ...productForm, description: event.target.value })
                  }
                />
              </Field>
              <div className="flex gap-2 md:col-span-2">
                <Button type="submit" disabled={savingProduct}>
                  {savingProduct ? "Saving..." : editingProduct ? "Save changes" : "Create product"}
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  onClick={() => {
                    setProductFormOpen(false);
                    setEditingProduct(null);
                  }}
                >
                  Cancel
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      ) : null}

      {selectedProductId && selectedProduct ? (
        <Card>
          <CardHeader>
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <CardTitle>Variants — {selectedProduct.name}</CardTitle>
                <CardDescription>
                  Variants are the stockable units. SKUs are unique within the
                  workspace.
                </CardDescription>
              </div>
              {canWrite ? (
                <Button onClick={openCreateVariant}>
                  <Plus aria-hidden="true" />
                  New variant
                </Button>
              ) : null}
            </div>
          </CardHeader>
          <CardContent className="grid gap-4">
            {variantsLoading ? (
              <p className="text-sm text-muted-foreground">Loading variants...</p>
            ) : variants.length === 0 ? (
              <EmptyState
                title="No variants"
                description="Add a SKU, price, and currency before inventory can reference this product."
              />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full min-w-140 text-sm">
                  <thead>
                    <tr className="border-b text-left text-muted-foreground">
                      <th className="py-2 pr-4 font-medium">SKU</th>
                      <th className="py-2 pr-4 font-medium">Name</th>
                      <th className="py-2 pr-4 font-medium">Price</th>
                      <th className="py-2 pr-4 font-medium">Cost</th>
                      <th className="py-2 pr-4 font-medium">Default</th>
                      <th className="py-2 pr-4 font-medium">Status</th>
                      <th className="py-2 text-right font-medium">Actions</th>
                    </tr>
                  </thead>
                  <tbody>
                    {variants.map((variant) => (
                      <tr key={variant.id} className="border-b last:border-0">
                        <td className="py-3 pr-4 font-medium">{variant.sku}</td>
                        <td className="py-3 pr-4">{variant.name}</td>
                        <td className="py-3 pr-4">
                          {formatMoney(variant.price_minor, variant.currency)}
                        </td>
                        <td className="py-3 pr-4">
                          {formatMoney(variant.cost_minor, variant.currency)}
                        </td>
                        <td className="py-3 pr-4">
                          {variant.is_default ? (
                            <Badge variant="secondary">Default</Badge>
                          ) : (
                            "—"
                          )}
                        </td>
                        <td className="py-3 pr-4">
                          <StatusPill status={variant.status} />
                        </td>
                        <td className="py-3 text-right">
                          {canWrite ? (
                            <div className="flex justify-end gap-1">
                              <Button
                                size="icon-sm"
                                variant="ghost"
                                aria-label={`Edit ${variant.sku}`}
                                onClick={() => openEditVariant(variant)}
                              >
                                <Pencil aria-hidden="true" />
                              </Button>
                              <Button
                                size="icon-sm"
                                variant="ghost"
                                aria-label={`Archive ${variant.sku}`}
                                onClick={() => void handleArchiveVariant(variant)}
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

            {variantFormOpen ? (
              <form className="grid gap-4 rounded-lg border p-4 md:grid-cols-3" onSubmit={handleVariantSubmit}>
                <Field label="SKU" htmlFor="variant-sku">
                  <Input
                    id="variant-sku"
                    required
                    maxLength={64}
                    value={variantForm.sku}
                    onChange={(event) =>
                      setVariantForm({ ...variantForm, sku: event.target.value })
                    }
                  />
                </Field>
                <Field label="Variant name" htmlFor="variant-name">
                  <Input
                    id="variant-name"
                    required
                    maxLength={200}
                    value={variantForm.name}
                    onChange={(event) =>
                      setVariantForm({ ...variantForm, name: event.target.value })
                    }
                  />
                </Field>
                <Field label="Barcode" htmlFor="variant-barcode">
                  <Input
                    id="variant-barcode"
                    maxLength={64}
                    value={variantForm.barcode}
                    onChange={(event) =>
                      setVariantForm({ ...variantForm, barcode: event.target.value })
                    }
                  />
                </Field>
                <Field label="Price" htmlFor="variant-price" hint="Major currency units">
                  <Input
                    id="variant-price"
                    type="number"
                    min="0"
                    step="0.01"
                    value={variantForm.price}
                    onChange={(event) =>
                      setVariantForm({ ...variantForm, price: event.target.value })
                    }
                  />
                </Field>
                <Field label="Cost" htmlFor="variant-cost" hint="Major currency units">
                  <Input
                    id="variant-cost"
                    type="number"
                    min="0"
                    step="0.01"
                    value={variantForm.cost}
                    onChange={(event) =>
                      setVariantForm({ ...variantForm, cost: event.target.value })
                    }
                  />
                </Field>
                <Field label="Currency" htmlFor="variant-currency">
                  <Input
                    id="variant-currency"
                    maxLength={3}
                    value={variantForm.currency}
                    onChange={(event) =>
                      setVariantForm({ ...variantForm, currency: event.target.value })
                    }
                  />
                </Field>
                <label className="flex items-center gap-2 text-sm md:col-span-3">
                  <input
                    type="checkbox"
                    checked={variantForm.isDefault}
                    onChange={(event) =>
                      setVariantForm({ ...variantForm, isDefault: event.target.checked })
                    }
                  />
                  Default variant
                </label>
                <div className="flex gap-2 md:col-span-3">
                  <Button type="submit" disabled={savingVariant}>
                    {savingVariant
                      ? "Saving..."
                      : editingVariant
                        ? "Save variant"
                        : "Create variant"}
                  </Button>
                  <Button
                    type="button"
                    variant="outline"
                    onClick={() => {
                      setVariantFormOpen(false);
                      setEditingVariant(null);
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

      <Card>
        <CardHeader>
          <CardTitle>Catalogue settings</CardTitle>
          <CardDescription>
            Categories and units are shared across every product in this workspace.
          </CardDescription>
        </CardHeader>
        <CardContent className="grid gap-6 lg:grid-cols-2">
          <div className="grid gap-3">
            <h2 className="text-sm font-semibold">Categories</h2>
            {categories.length === 0 ? (
              <p className="text-sm text-muted-foreground">No categories yet.</p>
            ) : (
              <ul className="grid gap-2">
                {categories.map((category) => (
                  <li
                    key={category.id}
                    className="flex items-center justify-between gap-3 rounded-lg border px-3 py-2"
                  >
                    <div>
                      <p className="text-sm font-medium">{category.name}</p>
                      <p className="text-xs text-muted-foreground">/{category.slug}</p>
                    </div>
                    {canWrite ? (
                      <Button
                        size="icon-sm"
                        variant="ghost"
                        aria-label={`Delete category ${category.name}`}
                        onClick={() => void handleDeleteCategory(category)}
                      >
                        <Trash2 aria-hidden="true" />
                      </Button>
                    ) : null}
                  </li>
                ))}
              </ul>
            )}
            {canWrite ? (
              <form className="grid gap-2 sm:grid-cols-[1fr_1fr_auto]" onSubmit={handleCreateCategory}>
                <Input
                  aria-label="Category name"
                  placeholder="Category name"
                  required
                  value={newCategoryName}
                  onChange={(event) => setNewCategoryName(event.target.value)}
                />
                <Input
                  aria-label="Category slug"
                  placeholder="Slug (optional)"
                  value={newCategorySlug}
                  onChange={(event) => setNewCategorySlug(event.target.value)}
                />
                <Button type="submit" variant="outline" disabled={savingReference}>
                  Add
                </Button>
              </form>
            ) : null}
          </div>

          <div className="grid gap-3">
            <h2 className="text-sm font-semibold">Units of measure</h2>
            {units.length === 0 ? (
              <p className="text-sm text-muted-foreground">No units yet.</p>
            ) : (
              <ul className="grid gap-2">
                {units.map((unit) => (
                  <li
                    key={unit.id}
                    className="flex items-center justify-between gap-3 rounded-lg border px-3 py-2"
                  >
                    <div>
                      <p className="text-sm font-medium">
                        {unit.code} — {unit.name}
                      </p>
                      <p className="text-xs text-muted-foreground">
                        {unit.allows_fraction ? "Fractional" : "Whole units"}
                      </p>
                    </div>
                    {canWrite ? (
                      <Button
                        size="icon-sm"
                        variant="ghost"
                        aria-label={`Delete unit ${unit.code}`}
                        onClick={() => void handleDeleteUnit(unit)}
                      >
                        <Trash2 aria-hidden="true" />
                      </Button>
                    ) : null}
                  </li>
                ))}
              </ul>
            )}
            {canWrite ? (
              <form className="grid gap-2 sm:grid-cols-[1fr_1fr_auto]" onSubmit={handleCreateUnit}>
                <Input
                  aria-label="Unit code"
                  placeholder="Code"
                  required
                  maxLength={20}
                  value={newUnitCode}
                  onChange={(event) => setNewUnitCode(event.target.value)}
                />
                <Input
                  aria-label="Unit name"
                  placeholder="Unit name"
                  required
                  value={newUnitName}
                  onChange={(event) => setNewUnitName(event.target.value)}
                />
                <Button type="submit" variant="outline" disabled={savingReference}>
                  Add
                </Button>
              </form>
            ) : null}
          </div>
        </CardContent>
      </Card>
    </div>
  );
}

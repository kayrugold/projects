import React, { useEffect, useState } from 'react';
import { ExternalLink, ShoppingBag, ZoomIn, X } from 'lucide-react';

interface CargoVariant {
  id: number;
  price: number;
  title: string;
  sku?: string;
}

interface CargoImage {
  src: string;
  variant_ids?: number[];
  default?: boolean;
}

interface CargoProduct {
  id: string;
  title: string;
  description: string;
  category?: string;
  images: CargoImage[];
  variants: CargoVariant[];
}

const USD = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' });

export function CargoBayMerch() {
  const [items, setItems] = useState<CargoProduct[]>([]);
  const [selectedVariant, setSelectedVariant] = useState<Record<string, number>>({});
  const [busyId, setBusyId] = useState<string | null>(null);
  const [notice, setNotice] = useState<string>('');
  const [zoom, setZoom] = useState<{ src: string; title: string } | null>(null);

  useEffect(() => {
    let active = true;
    fetch('/data/catalog.json', { cache: 'no-store' })
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        if (!active || !data || !Array.isArray(data.cargo)) return;
        setItems(data.cargo);
        const initial: Record<string, number> = {};
        for (const item of data.cargo) {
          if (item.variants?.[0]) initial[item.id] = item.variants[0].id;
        }
        setSelectedVariant(initial);
      })
      .catch(() => {});
    return () => { active = false; };
  }, []);

  async function startCheckout(item: CargoProduct) {
    const variantId = selectedVariant[item.id] ?? item.variants[0]?.id;
    if (!variantId) return;
    setBusyId(item.id);
    setNotice('');
    try {
      const res = await fetch('/merch-api/create-checkout', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ productId: item.id, variantId, attempt: crypto.randomUUID() }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok || !data.url) throw new Error(data.error || 'Checkout unavailable.');
      window.location.assign(data.url);
    } catch (err: any) {
      setNotice(err?.message || 'Unable to start checkout right now.');
      setBusyId(null);
    }
  }

  return (
    <div className="space-y-4">
      {notice && (
        <div className="p-3 rounded-lg border border-amber-500/40 bg-amber-950/30 text-amber-200 text-xs font-mono" role="status">
          {notice}
        </div>
      )}

      {items.length > 0 && (
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-6">
          {items.map((item) => {
            const vid = selectedVariant[item.id] ?? item.variants[0]?.id;
            const variant = item.variants.find((v) => v.id === vid) || item.variants[0];
            const matchingImgs = item.images.filter((im) => !im.variant_ids?.length || (variant && im.variant_ids.includes(variant.id)));
            const photo = matchingImgs.find((im) => im.default) || matchingImgs[0] || item.images[0];
            return (
              <div
                key={item.id}
                className="border border-emerald-500/30 bg-zinc-900/80 p-5 rounded-lg space-y-4 flex flex-col"
              >
                <button
                  type="button"
                  onClick={() => photo && setZoom({ src: photo.src, title: item.title })}
                  className="w-full aspect-square bg-zinc-950 border border-zinc-800 rounded flex items-center justify-center overflow-hidden relative group cursor-zoom-in"
                >
                  {photo && (
                    <img
                      src={photo.src}
                      alt={item.title}
                      loading="lazy"
                      className="w-full h-full object-contain transition-transform duration-300 group-hover:scale-105"
                    />
                  )}
                  <span className="absolute right-2 bottom-2 px-2 py-0.5 rounded bg-black/80 border border-zinc-700 text-[10px] font-mono text-emerald-300 flex items-center gap-1">
                    <ZoomIn className="w-3 h-3" /> Zoom
                  </span>
                </button>
                <div className="space-y-2 flex-1 flex flex-col">
                  <h4 className="text-base font-bold text-zinc-100">{item.title}</h4>
                  <p className="text-xs text-zinc-400 line-clamp-3">{item.description}</p>
                  {item.variants.length > 1 && (
                    <select
                      aria-label={`Select size or option for ${item.title}`}
                      value={variant?.id}
                      onChange={(e) => setSelectedVariant((prev) => ({ ...prev, [item.id]: Number(e.target.value) }))}
                      className="w-full bg-zinc-950 border border-zinc-700 text-zinc-200 rounded px-2.5 py-2 text-xs font-mono"
                    >
                      {item.variants.map((v) => (
                        <option key={v.id} value={v.id}>
                          {v.title} — {USD.format(v.price / 100)}
                        </option>
                      ))}
                    </select>
                  )}
                  <div className="pt-2 mt-auto flex items-center justify-between border-t border-zinc-800">
                    <span className="text-lg font-bold text-emerald-400 font-mono">
                      {variant ? USD.format(variant.price / 100) : ''}
                    </span>
                    <button
                      type="button"
                      disabled={busyId === item.id}
                      onClick={() => startCheckout(item)}
                      className="px-4 py-2 rounded bg-emerald-500 hover:bg-emerald-400 disabled:opacity-50 text-zinc-950 font-bold text-xs uppercase tracking-wider flex items-center gap-1.5 cursor-pointer"
                    >
                      <ShoppingBag className="w-3.5 h-3.5" />
                      {busyId === item.id ? 'Starting…' : 'Buy Now'}
                    </button>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}

      <div className="p-4 rounded-lg border border-amber-500/30 bg-zinc-900/70 flex flex-wrap items-center justify-between gap-3">
        <div>
          <span className="text-[10px] font-mono uppercase tracking-widest text-amber-400">Also from the Studio</span>
          <p className="text-sm font-bold text-zinc-100">Looking for Linehaul &amp; Trucking Gear?</p>
        </div>
        <a
          href="/trucking-shirts/"
          className="px-4 py-2 rounded bg-amber-400 hover:bg-amber-300 text-zinc-950 font-bold text-xs uppercase tracking-wider flex items-center gap-1.5"
        >
          Visit Linehaul Outfitter <ExternalLink className="w-3.5 h-3.5" />
        </a>
      </div>

      {zoom && (
        <div
          className="fixed inset-0 z-[200] bg-black/90 backdrop-blur-xs flex flex-col items-center justify-center p-4 gap-3"
          role="dialog"
          aria-modal="true"
          onClick={() => setZoom(null)}
        >
          <div className="w-full max-w-3xl flex items-center justify-between text-xs font-mono text-zinc-200" onClick={(e) => e.stopPropagation()}>
            <span>{zoom.title}</span>
            <button type="button" onClick={() => setZoom(null)} className="px-3 py-1 rounded border border-zinc-700 bg-zinc-900 hover:border-emerald-400 flex items-center gap-1 cursor-pointer">
              <X className="w-3.5 h-3.5" /> Close
            </button>
          </div>
          <img
            src={zoom.src}
            alt={zoom.title}
            className="max-w-full max-h-[82vh] object-contain rounded border border-zinc-800 bg-zinc-950"
            onClick={(e) => e.stopPropagation()}
          />
        </div>
      )}
    </div>
  );
}

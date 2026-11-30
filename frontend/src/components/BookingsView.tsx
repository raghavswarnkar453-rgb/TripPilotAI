"use client";

import { useState } from "react";
import { BedDouble, Bus, Car, Check, ExternalLink, Info, Plane, TrainFront } from "lucide-react";
import type { BookingsInfo, StayOption, TransportOption } from "@/lib/trip-schema";
import { formatINR } from "@/lib/format";

const MODE_ICON = { flight: Plane, train: TrainFront, bus: Bus, car: Car } as const;
type Sort = "recommended" | "cheapest" | "fastest";

function hours(h: number): string {
  const whole = Math.floor(h);
  const mins = Math.round((h - whole) * 60);
  return mins ? `${whole} h ${mins} min` : `${whole} h`;
}

function LinkButtons({ links }: { links: { provider: string; label: string; url: string }[] }) {
  return (
    <div className="mt-3 flex flex-wrap gap-2">
      {links.map((l) => (
        <a
          key={l.url}
          href={l.url}
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium text-slate-800 hover:border-teal-500 hover:text-teal-700"
        >
          {l.label}
          <ExternalLink className="h-3.5 w-3.5" aria-hidden />
          <span className="sr-only">(opens {l.provider})</span>
        </a>
      ))}
    </div>
  );
}

function Badge({ children, tone }: { children: React.ReactNode; tone: "teal" | "green" | "amber" }) {
  const tones = { teal: "bg-teal-600 text-white", green: "bg-emerald-50 text-emerald-800 ring-1 ring-emerald-200", amber: "bg-amber-50 text-amber-800 ring-1 ring-amber-200" };
  return <span className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold ${tones[tone]}`}>{children}</span>;
}

function TransportCard({ o }: { o: TransportOption }) {
  const Icon = MODE_ICON[o.mode];
  return (
    <article className={`rounded-2xl border bg-white p-5 shadow-sm ${o.recommended ? "border-teal-500 ring-1 ring-teal-500" : "border-slate-200"}`}>
      <header className="flex flex-wrap items-start justify-between gap-2">
        <div className="flex items-center gap-3">
          <span className="grid h-10 w-10 place-items-center rounded-xl bg-teal-50 text-teal-700">
            <Icon className="h-5 w-5" aria-hidden />
          </span>
          <div>
            <h4 className="font-semibold text-slate-900">{o.title}</h4>
            <p className="text-sm text-slate-500">About {hours(o.duration_hours)} each way</p>
          </div>
        </div>
        <div className="flex flex-wrap gap-1.5">
          {o.recommended && <Badge tone="teal"><Check className="h-3 w-3" aria-hidden />Recommended</Badge>}
          <Badge tone={o.fits_budget ? "green" : "amber"}>{o.fits_budget ? "Fits your budget" : "Stretches your budget"}</Badge>
        </div>
      </header>
      <p className="mt-3 text-2xl font-bold text-slate-900">
        {formatINR(o.price_min)} - {formatINR(o.price_max)}
        <span className="ml-1.5 text-sm font-medium text-slate-500">{o.price_unit}</span>
      </p>
      <p className="text-sm text-slate-600">
        Whole group, return: <span className="font-semibold">{formatINR(o.group_round_trip_min)} - {formatINR(o.group_round_trip_max)}</span>
      </p>
      {o.why && <p className="mt-2 text-sm text-teal-800">{o.why}</p>}
      {o.note && <p className="mt-1 text-xs text-slate-500">{o.note}</p>}
      <LinkButtons links={o.links} />
    </article>
  );
}

function StayCard({ s }: { s: StayOption }) {
  return (
    <article className={`rounded-2xl border bg-white p-5 shadow-sm ${s.recommended ? "border-teal-500 ring-1 ring-teal-500" : "border-slate-200"}`}>
      <header className="flex flex-wrap items-start justify-between gap-2">
        <div className="flex items-center gap-3">
          <span className="grid h-10 w-10 place-items-center rounded-xl bg-indigo-50 text-indigo-700">
            <BedDouble className="h-5 w-5" aria-hidden />
          </span>
          <h4 className="font-semibold text-slate-900">{s.title}</h4>
        </div>
        <div className="flex flex-wrap gap-1.5">
          {s.recommended && <Badge tone="teal"><Check className="h-3 w-3" aria-hidden />Recommended</Badge>}
          <Badge tone={s.fits_budget ? "green" : "amber"}>{s.fits_budget ? "Fits your budget" : "Stretches your budget"}</Badge>
        </div>
      </header>
      <p className="mt-3 text-2xl font-bold text-slate-900">
        {formatINR(s.nightly_min)} - {formatINR(s.nightly_max)}
        <span className="ml-1.5 text-sm font-medium text-slate-500">per room, per night</span>
      </p>
      <p className="text-sm text-slate-600">
        Whole stay: <span className="font-semibold">{formatINR(s.total_min)} - {formatINR(s.total_max)}</span>
      </p>
      <p className="mt-2 text-sm text-slate-600">{s.description}</p>
      <LinkButtons links={s.links} />
    </article>
  );
}

export function BookingsView({ bookings }: { bookings: BookingsInfo }) {
  const [sort, setSort] = useState<Sort>("recommended");

  const transport = [...bookings.transport].sort((a, b) => {
    if (sort === "cheapest") return a.group_round_trip_min - b.group_round_trip_min;
    if (sort === "fastest") return a.duration_hours - b.duration_hours;
    return Number(b.recommended) - Number(a.recommended) || a.group_round_trip_min - b.group_round_trip_min;
  });

  return (
    <div className="space-y-8">
      <p className="flex items-start gap-2 rounded-xl border border-sky-200 bg-sky-50 p-3 text-sm text-sky-900">
        <Info className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />
        <span>
          <strong>Estimates, not live fares.</strong> Nothing is booked here. Each button opens the provider&apos;s own site with your trip
          pre-filled, where you can compare real prices and book.
        </span>
      </p>

      {bookings.notes.length > 0 && (
        <ul className="space-y-1.5 text-sm text-slate-700">
          {bookings.notes.map((n, i) => (
            <li key={i} className="rounded-lg bg-slate-100 px-3 py-2">{n}</li>
          ))}
        </ul>
      )}

      {transport.length > 0 && (
        <section aria-label="Getting there">
          <div className="mb-3 flex flex-wrap items-end justify-between gap-2">
            <div>
              <h3 className="text-lg font-bold text-slate-900">Getting there</h3>
              {bookings.origin && bookings.distance_km != null && (
                <p className="text-sm text-slate-500">
                  {bookings.origin} to your destination: about {bookings.distance_km} km in a straight line (about {bookings.road_km_estimate} km by road).
                </p>
              )}
            </div>
            <div className="flex gap-1 rounded-lg bg-slate-100 p-1" role="group" aria-label="Sort options">
              {(["recommended", "cheapest", "fastest"] as const).map((s) => (
                <button
                  key={s}
                  onClick={() => setSort(s)}
                  aria-pressed={sort === s}
                  className={`rounded-md px-3 py-1 text-sm font-medium capitalize ${sort === s ? "bg-white text-slate-900 shadow-sm" : "text-slate-600 hover:text-slate-900"}`}
                >
                  {s}
                </button>
              ))}
            </div>
          </div>
          <div className="grid gap-4 lg:grid-cols-2">
            {transport.map((o) => (
              <TransportCard key={o.mode} o={o} />
            ))}
          </div>
        </section>
      )}

      {bookings.stays.length > 0 && (
        <section aria-label="Where to stay">
          <h3 className="mb-1 text-lg font-bold text-slate-900">Where to stay</h3>
          <p className="mb-3 text-sm text-slate-500">
            {bookings.nights} night{bookings.nights > 1 ? "s" : ""}, {bookings.rooms} room{bookings.rooms > 1 ? "s" : ""}. Typical price ranges by comfort level.
          </p>
          <div className="grid gap-4 lg:grid-cols-3">
            {bookings.stays.map((s) => (
              <StayCard key={s.tier} s={s} />
            ))}
          </div>
        </section>
      )}
    </div>
  );
}

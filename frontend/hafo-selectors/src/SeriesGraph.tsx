import { useMemo, useState } from "preact/hooks";
import type { JSX } from "preact";

import { withNames } from "./equation";
import type { Translate } from "./i18n";
import type { InputPreview } from "./sources";
import type { SelectorHass } from "./types";

const KINDS = ["measured", "predicted", "usual"] as const;
/** Where an hour is from: the recorder, a forecast, or the usual pattern. */
type Kind = (typeof KINDS)[number];

interface Hour {
  time: Date;
  value: number | null;
  kind: Kind;
  /** The equation that forecasts the hour. */
  source: string | null;
}

function hoursOf({ start, past, ahead, sources }: InputPreview): Hour[] {
  return [...past, ...ahead].map((value, index) => {
    const source = sources[index - past.length] ?? null;
    const forecastKind = source === null ? "usual" : "predicted";
    return {
      time: new Date((start + index * 3600) * 1000),
      value,
      kind: index < past.length ? "measured" : forecastKind,
      source,
    };
  });
}

/** Return the line through the hours of a kind, joined to the hour before them, with a height of 1 per value. */
function lineOf(hours: Hour[], kind: Kind, heightOf: (value: number) => number): string {
  let line = "";
  let drawnTo = -1;
  hours.forEach(({ value, kind: own }, index) => {
    const before = hours[index - 1]?.value ?? null;
    if (own !== kind || value === null || before === null) {
      return;
    }
    if (drawnTo !== index - 1) {
      line += `M${index - 0.5} ${heightOf(before)}`;
    }
    line += `L${index + 0.5} ${heightOf(value)}`;
    drawnTo = index;
  });
  return line;
}

interface SeriesGraphProps {
  hass: SelectorHass | null;
  name: string;
  /** What to show, or undefined while it is not there yet. */
  preview: InputPreview | undefined;
  /** Whether the hours ahead are what is to be forecast, and so left empty. */
  isToForecast?: boolean;
  t: Translate;
}

/** The values of a series over the last days and the next ones, where pointing at an hour tells what it is from. */
export function SeriesGraph({ hass, name, preview, isToForecast = false, t }: SeriesGraphProps): JSX.Element {
  const [pointed, setPointed] = useState<number | null>(null);
  const language = hass?.language;
  const timeZone = hass?.config?.time_zone;
  const graph = useMemo(() => {
    const all = preview === undefined ? [] : hoursOf(preview);
    const hours = isToForecast ? all.filter(({ kind }) => kind === "measured") : all;
    const values = hours.flatMap(({ value }) => (value === null ? [] : [value]));
    const [lowest, highest] = [Math.min(...values), Math.max(...values)];
    // A value that never changes is a line through the middle
    const heightOf = (value: number): number => (highest > lowest ? 1 - (value - lowest) / (highest - lowest) : 0.5);
    const zone = timeZone === undefined ? {} : { timeZone };
    const hourOfDay = new Intl.DateTimeFormat("en", { hour: "numeric", hourCycle: "h23", ...zone });
    return {
      width: all.length,
      hours,
      heightOf,
      scale: values.length === 0 ? [] : [...new Set([lowest, highest])],
      lines: KINDS.map((kind) => ({ kind, line: lineOf(hours, kind, heightOf) })).filter(({ line }) => line !== ""),
      midnights: hours.flatMap(({ time }, index) => (Number(hourOfDay.format(time)) === 0 ? [index] : [])),
      dayName: new Intl.DateTimeFormat(language, { weekday: "short", ...zone }),
      timeName: new Intl.DateTimeFormat(language, { weekday: "short", hour: "numeric", minute: "2-digit", ...zone }),
    };
  }, [preview, isToForecast, language, timeZone]);

  const { width, hours, heightOf, scale, lines, midnights, dayName, timeName } = graph;
  const written = (value: number): string => {
    // Three digits are enough, but a whole number keeps all of its own
    const digits = Math.abs(value) < 100 ? { maximumSignificantDigits: 3 } : { maximumFractionDigits: 0 };
    return [new Intl.NumberFormat(language, digits).format(value), preview?.unit].filter(Boolean).join(" ");
  };
  const across = (index: number): string => `${(index / width) * 100}%`;
  const hour = pointed === null ? undefined : hours[pointed];
  const height = hour?.value == null ? null : heightOf(hour.value);

  const point = (event: JSX.TargetedPointerEvent<HTMLElement>): void => {
    const plot = event.currentTarget.getBoundingClientRect();
    const index = Math.floor(((event.clientX - plot.left) / plot.width) * width);
    setPointed(Math.min(Math.max(index, 0), width - 1));
  };

  return (
    <div class="graph">
      <div
        class="plot"
        role="img"
        aria-label={t("inputs.options.graph", { name })}
        onPointerDown={point}
        onPointerMove={point}
        onPointerLeave={() => setPointed(null)}
      >
        <svg viewBox={`0 0 ${Math.max(width, 1)} 1`} preserveAspectRatio="none">
          {hours.length < width && (
            <rect class="to-forecast" x={hours.length} width={width - hours.length} y="0" height="1" />
          )}
          {midnights.map((index) => (
            <line key={index} class="midnight" x1={index} x2={index} y1="0" y2="1" />
          ))}
          {preview !== undefined && (
            <line class="now" x1={preview.past.length} x2={preview.past.length} y1="0" y2="1" />
          )}
          {lines.map(({ kind, line }) => (
            <path key={kind} class={kind} d={line} />
          ))}
          {pointed !== null && hour !== undefined && (
            <line class="now" x1={pointed + 0.5} x2={pointed + 0.5} y1="0" y2="1" />
          )}
        </svg>
        {hours.length < width && (
          <span class="to-forecast" style={{ left: across(hours.length) }}>
            {t("equations.options.to_forecast")}
          </span>
        )}
        {pointed !== null && hour !== undefined && height !== null && (
          <span class={`dot ${hour.kind}`} style={{ left: across(pointed + 0.5), top: `${height * 100}%` }} />
        )}
      </div>
      <div class="days" aria-hidden="true">
        {midnights.map((index) => (
          // A name at the very end has no room
          <span key={index} style={{ left: across(index) }}>
            {index < width * 0.95 && dayName.format(hours[index]?.time)}
          </span>
        ))}
      </div>
      <div class="foot">
        <div class="legend">
          {hour === undefined ? (
            lines.map(({ kind }) => (
              <span key={kind}>
                <i class={kind} />
                {t(`inputs.options.${kind}`)}
              </span>
            ))
          ) : (
            <span>
              <i class={hour.kind} />
              <b>{hour.value === null ? "?" : written(hour.value)}</b> {timeName.format(hour.time)}
              {" · "}
              {hour.source === null ? t(`inputs.options.${hour.kind}`) : withNames(hass, hour.source)}
            </span>
          )}
        </div>
        <div class="scale" aria-hidden="true">
          {scale.map(written).join(" \u2013 ")}
        </div>
      </div>
    </div>
  );
}

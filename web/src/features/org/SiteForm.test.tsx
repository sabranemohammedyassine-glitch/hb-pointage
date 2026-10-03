import { act, fireEvent, screen } from "@testing-library/react";
import { useState } from "react";
import { describe, expect, it, vi } from "vitest";

import { AuthContext, type AuthState } from "../../auth/AuthProvider";
import { ME_HR, renderWithProviders } from "../../test/utils";
import { EMPTY_SITE, siteBody, SiteForm, type SiteFormState } from "./SiteForm";

// Leaflet needs a real layout engine; replace the map with inspectable stand-ins.
let mapClick: ((e: { latlng: { lat: number; lng: number } }) => void) | undefined;
vi.mock("react-leaflet", () => ({
  MapContainer: ({ children }: { children: React.ReactNode }) => (
    <div data-testid="map">{children}</div>
  ),
  TileLayer: () => null,
  Circle: ({ center, radius }: { center: [number, number]; radius: number }) => (
    <div data-testid="geofence" data-radius={radius} data-center={center.join(",")} />
  ),
  CircleMarker: () => null,
  useMap: () => ({ setView: vi.fn(), getZoom: () => 12 }),
  useMapEvents: (handlers: { click: typeof mapClick }) => {
    mapClick = handlers.click;
    return null;
  },
}));

const auth: AuthState = {
  me: { ...ME_HR, roles: ["COMPANY_ADMIN"] },
  loading: false,
  login: vi.fn(),
  logout: vi.fn(),
  hasRole: () => false,
};

function Harness({ onState }: { onState?: (s: SiteFormState) => void }) {
  const [state, setState] = useState<SiteFormState>(EMPTY_SITE);
  return (
    <AuthContext.Provider value={auth}>
      <SiteForm
        value={state}
        onChange={(s) => {
          setState(s);
          onState?.(s);
        }}
        errors={{}}
        showCompany={false}
      />
    </AuthContext.Provider>
  );
}

describe("SiteForm geofence", () => {
  it("places the centre from a map click and binds the circle to the radius field", () => {
    renderWithProviders(<Harness />);
    expect(screen.queryByTestId("geofence")).not.toBeInTheDocument(); // no position yet

    act(() => mapClick?.({ latlng: { lat: 34.02088249, lng: -6.84165012 } }));
    const circle = screen.getByTestId("geofence");
    expect(circle).toHaveAttribute("data-center", "34.020882,-6.84165");
    expect(circle).toHaveAttribute("data-radius", "100");
    expect(screen.getByLabelText(/latitude/i)).toHaveValue("34.020882");

    fireEvent.change(screen.getByTestId("radius-input"), { target: { value: "250" } });
    expect(screen.getByTestId("geofence")).toHaveAttribute("data-radius", "250");
  });

  it("typing coordinates moves the circle", () => {
    renderWithProviders(<Harness />);
    fireEvent.change(screen.getByLabelText(/latitude/i), { target: { value: "33.895" } });
    fireEvent.change(screen.getByLabelText(/longitude/i), { target: { value: "-5.5547" } });
    expect(screen.getByTestId("geofence")).toHaveAttribute("data-center", "33.895,-5.5547");
  });
});

describe("siteBody", () => {
  it("converts form strings to the API payload", () => {
    expect(
      siteBody({
        ...EMPTY_SITE,
        name: "Dépôt",
        lat: "34.26",
        lng: "-6.58",
        radius_m: "120",
        city: "",
      }),
    ).toMatchObject({
      name: "Dépôt",
      lat: 34.26,
      lng: -6.58,
      radius_m: 120,
      city: null,
      out_of_zone_policy: null,
    });
  });
});

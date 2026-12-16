-- Optional seller quotes for one ticket at a specific event occurrence.
-- A NULL fee means the seller has not disclosed the full checkout cost.
CREATE TABLE IF NOT EXISTS public.event_offers (
    event_id integer NOT NULL REFERENCES public.events(id) ON DELETE CASCADE,
    booking_url text NOT NULL CHECK (booking_url ~ '^https?://[^[:space:]]+$'),
    ticket_type text NOT NULL DEFAULT 'Standard' CHECK (btrim(ticket_type) <> ''),
    currency text NOT NULL CHECK (currency ~ '^[A-Z]{3}$'),
    price numeric(12, 2) NOT NULL CHECK (price >= 0 AND price <> 'NaN'),
    fees numeric(12, 2) CHECK (fees >= 0 AND fees <> 'NaN'),
    available boolean NOT NULL DEFAULT true,
    checked_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    valid_until timestamptz,
    PRIMARY KEY (event_id, booking_url, ticket_type, currency),
    CHECK (valid_until IS NULL OR valid_until > checked_at)
);

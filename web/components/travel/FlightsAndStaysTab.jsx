"use client";

import { useEffect, useMemo, useState } from "react";
import useSWR from "swr";
import ErrorState from "@/components/feedback/ErrorState";
import { useToast } from "@/components/feedback/ToastProvider";
import NoticeBox from "@/components/itinerary/NoticeBox";
import FlightResults from "@/components/travel/FlightResults";
import FlightSearchForm from "@/components/travel/FlightSearchForm";
import SavedFlights from "@/components/travel/SavedFlights";
import StayDialog from "@/components/travel/StayDialog";
import StaysSection from "@/components/travel/StaysSection";
import TestModeBanner from "@/components/travel/TestModeBanner";
import Spinner from "@/components/ui/Spinner";
import { toFriendlyMessage } from "@/lib/api/errors";
import {
  createTripStay,
  deleteTripFlight,
  deleteTripStay,
  refreshTripFlight,
  saveTripFlight,
  searchTripFlights,
  updateTripStay,
} from "@/lib/api/travel";
import { canEdit } from "@/lib/trips";

export default function FlightsAndStaysTab({ trip, onTripMutated }) {
  const { showToast } = useToast();
  const editable = canEdit(trip?.my_role);

  const { data, error, isLoading, mutate } = useSWR(
    trip?.id ? `/trips/${trip.id}/travel` : null
  );

  const [nowMs, setNowMs] = useState(null);
  useEffect(() => {
    const init = setTimeout(() => setNowMs(Date.now()), 0);
    const interval = setInterval(() => setNowMs(Date.now()), 30000);
    return () => {
      clearTimeout(init);
      clearInterval(interval);
    };
  }, []);

  const [searching, setSearching] = useState(false);
  const [hasSearched, setHasSearched] = useState(false);
  const [searchError, setSearchError] = useState("");
  const [offers, setOffers] = useState([]);

  const [savingOfferId, setSavingOfferId] = useState("");
  const [refreshingId, setRefreshingId] = useState("");
  const [removingFlightId, setRemovingFlightId] = useState("");

  const [stayDialogOpen, setStayDialogOpen] = useState(false);
  const [editingStay, setEditingStay] = useState(null);
  const [savingStay, setSavingStay] = useState(false);
  const [removingStayId, setRemovingStayId] = useState("");

  const savedOfferIds = useMemo(() => {
    const flights = Array.isArray(data?.flights) ? data.flights : [];
    return new Set(flights.map((f) => f.offer_id));
  }, [data]);

  async function handleSearch(payload) {
    setSearching(true);
    setHasSearched(true);
    setSearchError("");
    try {
      const res = await searchTripFlights(trip.id, payload);
      setOffers(Array.isArray(res?.offers) ? res.offers : []);
    } catch (err) {
      setSearchError(toFriendlyMessage(err));
      setOffers([]);
    } finally {
      setSearching(false);
    }
  }

  async function handleSaveOffer(offerId) {
    setSavingOfferId(offerId);
    try {
      await saveTripFlight(trip.id, offerId);
      await mutate();
      await onTripMutated?.();
      showToast({ type: "success", message: "Flight saved to trip" });
    } catch (err) {
      showToast({ type: "error", message: toFriendlyMessage(err) });
    } finally {
      setSavingOfferId("");
    }
  }

  async function handleRefreshFlight(flightId) {
    setRefreshingId(flightId);
    try {
      const updated = await refreshTripFlight(trip.id, flightId);
      await mutate();
      if (updated?.available === false) {
        showToast({ type: "error", message: "That flight offer is no longer available" });
      } else {
        showToast({ type: "success", message: "Flight offer refreshed" });
      }
    } catch (err) {
      showToast({ type: "error", message: toFriendlyMessage(err) });
    } finally {
      setRefreshingId("");
    }
  }

  async function handleRemoveFlight(flightId) {
    setRemovingFlightId(flightId);
    try {
      await deleteTripFlight(trip.id, flightId);
      await mutate();
      await onTripMutated?.();
      showToast({ type: "success", message: "Flight removed" });
    } catch (err) {
      showToast({ type: "error", message: toFriendlyMessage(err) });
    } finally {
      setRemovingFlightId("");
    }
  }

  async function handleSaveStay(payload, existingId) {
    setSavingStay(true);
    try {
      if (existingId) {
        await updateTripStay(trip.id, existingId, payload);
        showToast({ type: "success", message: "Stay updated" });
      } else {
        await createTripStay(trip.id, payload);
        showToast({ type: "success", message: "Stay added" });
      }
      setStayDialogOpen(false);
      setEditingStay(null);
      await mutate();
      await onTripMutated?.();
    } catch (err) {
      showToast({ type: "error", message: toFriendlyMessage(err) });
    } finally {
      setSavingStay(false);
    }
  }

  async function handleRemoveStay(stayId) {
    setRemovingStayId(stayId);
    try {
      await deleteTripStay(trip.id, stayId);
      await mutate();
      await onTripMutated?.();
      showToast({ type: "success", message: "Stay removed" });
    } catch (err) {
      showToast({ type: "error", message: toFriendlyMessage(err) });
    } finally {
      setRemovingStayId("");
    }
  }

  if (isLoading && !data) {
    return (
      <div className="mx-auto flex max-w-4xl items-center justify-center p-12">
        <Spinner size="lg" label="Loading flights and stays" />
      </div>
    );
  }

  if (error) {
    return (
      <div className="mx-auto max-w-4xl p-6">
        <ErrorState
          title="Could not load flights & stays"
          message={toFriendlyMessage(error)}
        />
      </div>
    );
  }

  const duffelConfigured = Boolean(data?.duffel_configured);
  const warnings = Array.isArray(data?.warnings) ? data.warnings : [];

  return (
    <div className="h-full overflow-y-auto px-4 py-6 md:px-6">
      <div className="mx-auto max-w-4xl space-y-6">
        <TestModeBanner duffelConfigured={duffelConfigured} />

        {warnings.length > 0 && (
          <NoticeBox
            title="Date mismatch notice"
            items={warnings}
            tone="warning"
          />
        )}

        <SavedFlights
          flights={data?.flights || []}
          canEdit={editable}
          refreshingId={refreshingId}
          removingId={removingFlightId}
          nowMs={nowMs}
          onRefresh={handleRefreshFlight}
          onRemove={handleRemoveFlight}
        />

        {editable && (
          <>
            <FlightSearchForm
              trip={trip}
              duffelConfigured={duffelConfigured}
              searching={searching}
              onSearch={handleSearch}
            />

            <FlightResults
              offers={offers}
              hasSearched={hasSearched}
              searching={searching}
              searchError={searchError}
              canEdit={editable}
              savedOfferIds={savedOfferIds}
              savingOfferId={savingOfferId}
              nowMs={nowMs}
              onSaveOffer={handleSaveOffer}
            />
          </>
        )}

        <StaysSection
          stays={data?.stays || []}
          canEdit={editable}
          removingId={removingStayId}
          onAddClick={() => {
            setEditingStay(null);
            setStayDialogOpen(true);
          }}
          onEditStay={(stay) => {
            setEditingStay(stay);
            setStayDialogOpen(true);
          }}
          onRemoveStay={handleRemoveStay}
        />
      </div>

      <StayDialog
        open={stayDialogOpen}
        trip={trip}
        editingStay={editingStay}
        saving={savingStay}
        onSubmit={handleSaveStay}
        onClose={() => {
          setStayDialogOpen(false);
          setEditingStay(null);
        }}
      />
    </div>
  );
}

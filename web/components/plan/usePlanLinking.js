"use client";

import { useCallback, useRef, useState } from "react";

export default function usePlanLinking(currentVersion = 0) {
  const [selectionState, setSelectionState] = useState({
    version: currentVersion,
    day: null,
    stopId: null,
    fitBump: 0,
  });
  const [openStop, setOpenStop] = useState(null);
  const detailsTriggerRef = useRef(null);

  const selectedDay =
    selectionState.version === currentVersion ? selectionState.day : null;
  const highlightedStopId =
    selectionState.version === currentVersion ? selectionState.stopId : null;
  const fitBump =
    selectionState.version === currentVersion ? selectionState.fitBump : 0;

  const handleSelectDay = useCallback(
    (dayNum) => {
      setSelectionState((prev) => ({
        version: currentVersion,
        day: dayNum,
        stopId: prev.version === currentVersion ? prev.stopId : null,
        fitBump: (prev.version === currentVersion ? prev.fitBump : 0) + 1,
      }));
    },
    [currentVersion]
  );

  const handleHighlightStop = useCallback(
    (stopId) => {
      setSelectionState((prev) => ({
        version: currentVersion,
        day: prev.version === currentVersion ? prev.day : null,
        stopId,
        fitBump: prev.version === currentVersion ? prev.fitBump : 0,
      }));
    },
    [currentVersion]
  );

  const handleOpenStop = useCallback((stop, triggerEl) => {
    detailsTriggerRef.current = triggerEl || null;
    setOpenStop(stop);
  }, []);

  const handleCloseDrawer = useCallback(() => {
    setOpenStop(null);
    requestAnimationFrame(() => {
      detailsTriggerRef.current?.focus();
    });
  }, []);

  return {
    selectedDay,
    highlightedStopId,
    fitBump,
    openStop,
    handleSelectDay,
    handleHighlightStop,
    handleOpenStop,
    handleCloseDrawer,
  };
}

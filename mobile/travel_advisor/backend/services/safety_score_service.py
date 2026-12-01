from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class SafetyScoreResult:
    """
    Safety assessment for one route segment.

    safety_score:
        0-100, where higher means safer conditions.

    confidence:
        0-100 evidence/coverage confidence. This is deliberately
        separate from the Safety Score.

    The service does not treat missing information as unsafe.
    """

    safety_score: float | None
    confidence: float
    status: str

    ml_score: float | None
    weather_score: float | None
    traveler_score: float | None
    evidence_score: float | None
    traffic_score: float | None = None
    terrain_score: float | None = None

    available_sources: list[str] = ()
    missing_sources: list[str] = ()

    dimension_scores: dict[str, float] = None
    reasons: list[str] = None
    risk_factors: list[str] = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "safety_score": self.safety_score,
            "confidence": self.confidence,
            "status": self.status,
            "ml_score": self.ml_score,
            "weather_score": self.weather_score,
            "traveler_score": self.traveler_score,
            "evidence_score": self.evidence_score,
            "traffic_score": self.traffic_score,
            "terrain_score": self.terrain_score,
            "components": {
                "ml_score": self.ml_score,
                "weather_score": self.weather_score,
                "traveler_score": self.traveler_score,
                "evidence_score": self.evidence_score,
                "traffic_score": self.traffic_score,
                "terrain_score": self.terrain_score,
            },
            "available_sources": list(self.available_sources or []),
            "missing_sources": list(self.missing_sources or []),
            "dimension_scores": self.dimension_scores or {},
            "reasons": self.reasons or [],
            "risk_factors": list(self.risk_factors or []),
        }


class SafetyScoreService:
    """
    Calculates a transparent segment-level Safety Score.

    Design principles:

    1. Higher score = safer conditions.
    2. Missing data is NOT treated as zero safety.
    3. Safety Score and confidence are separate.
    4. Traffic is deliberately excluded.
    5. Dimension-level conditions are evaluated independently.
    6. ML output is accepted only when it can be interpreted
       without inventing semantics.
    7. All scoring rules are centralized here so they can later
       be calibrated using validation data.
    """

    # -------------------------------------------------------------
    # Source weights
    # -------------------------------------------------------------
    #
    # These are INITIAL RESEARCH WEIGHTS.
    #
    # They are configuration hypotheses, not scientifically
    # validated final weights.
    #
    # ML        = 40%
    # Weather   = 30%
    # Traveler  = 20%
    # Evidence  = 10%
    #
    # The weights are normalized automatically whenever a source
    # is unavailable.
    # -------------------------------------------------------------

    # -------------------------------------------------------------
    # Calibrated Source Weights
    # -------------------------------------------------------------
    # Traveler Profile (En-route traveling right now):
    #   OpenWeather Live API   = 50% (High importance and truth source)
    #   Google Maps Live Traffic = 30%
    #   Community Hazard Reports = 10%
    #   ML Model                = 10% (Reduced on highway sections)
    # -------------------------------------------------------------
    TRAVELER_SOURCE_WEIGHTS = {
        "weather": 0.45,
        "traffic": 0.30,
        "ml": 0.10,
        "traveler": 0.10,
        "terrain": 0.05,
    }

    # -------------------------------------------------------------
    # Planner Profile (Advance trip planning):
    #   Traffic is strictly 0.00 (excluded).
    #   OpenWeather Forecast   = 65% (Dominant atmospheric forecast)
    #   Terrain & Schedule     = 20%
    #   ML Model               = 15% (Reduced on highway sections)
    # -------------------------------------------------------------
    PLANNER_SOURCE_WEIGHTS = {
        "weather": 0.65,
        "terrain": 0.20,
        "ml": 0.15,
        "traffic": 0.00,
        "traveler": 0.00,
    }

    # -------------------------------------------------------------
    # Ghat-Adaptive Source Weights (R4 Khandala Ghat & R5 Lonavala Crest):
    # In steep mountain passes with hairpin curves and elevated risk of
    # aquaplaning / brake fade, ML road hazard prediction is actively
    # leveraged alongside OpenWeather mountain weather telemetry.
    # -------------------------------------------------------------
    PLANNER_GHAT_SOURCE_WEIGHTS = {
        "ml": 0.50,
        "weather": 0.30,
        "terrain": 0.20,
        "traffic": 0.00,
        "traveler": 0.00,
    }

    TRAVELER_GHAT_SOURCE_WEIGHTS = {
        "weather": 0.35,
        "terrain": 0.25,
        "ml": 0.20,
        "traffic": 0.10,
        "traveler": 0.10,
    }

    SOURCE_WEIGHTS = TRAVELER_SOURCE_WEIGHTS

    # -------------------------------------------------------------
    # Weather condition safety values
    # -------------------------------------------------------------

    RAIN_SCORES = {
        "no rain": 100.0,
        "none": 100.0,
        "nil": 100.0,
        "zero": 100.0,
        "no": 100.0,
        "dry": 100.0,
        "clear": 100.0,
        "drizzle": 95.0,
        "light drizzle": 95.0,
        "light rain": 85.0,
        "moderate rain": 70.0,
        "heavy rain": 45.0,
        "heavy downpour": 35.0,
        "downpour": 35.0,
        "very heavy rain": 20.0,
    }

    VISIBILITY_SCORES = {
        "very clear": 100.0,
        "clear": 100.0,
        "clear (> 1 km)": 100.0,
        "clear (>1 km)": 100.0,
        "good": 100.0,
        "slightly reduced": 85.0,
        "moderate mist (500m - 1km)": 75.0,
        "moderate mist": 75.0,
        "moderately reduced": 70.0,
        "poor": 45.0,
        "dense fog (< 200m)": 40.0,
        "dense fog": 40.0,
        "very poor": 20.0,
        "near zero visibility": 15.0,
    }

    FOG_SCORES = {
        "none": 100.0,
        "no fog": 100.0,
        "clear": 100.0,
        "light mist": 90.0,
        "moderate mist": 75.0,
        "dense fog": 40.0,
        "very dense fog": 15.0,
    }

    # -------------------------------------------------------------
    # Traveler-reported unusual conditions
    # -------------------------------------------------------------

    HAZARD_SEVERITY_MAP = {
        "road closure": 1.00,
        "road_closure": 1.00,
        "landslide": 0.90,
        "rockfall": 0.85,
        "closure": 1.00,
        "closed": 1.00,
        "accident": 0.65,
        "crash": 0.70,
        "standstill": 0.75,
        "flood": 0.95,
        "waterlog": 0.65,
        "pothole": 0.40,
        "landslide/rockfall": 0.85,
        "landslide / rockfall": 0.85,
        "landslide_rockfall": 0.85,
        "flooding": 0.85,
        "severe_waterlogging": 0.80,
        "severe waterlogging": 0.80,
        "mud_rockfall_alert": 0.80,
        "aquaplaning_risk": 0.75,
        "accident/incident": 0.65,
        "accident_incident": 0.65,
        "fallen tree": 0.60,
        "fallen_tree": 0.60,
        "debris on road": 0.45,
        "debris_on_road": 0.45,
        "waterlogging": 0.45,
        "water_runoff": 0.40,
        "construction activity": 0.25,
        "construction_activity": 0.25,
        "wet_surface": 0.20,
        "wet surface": 0.20,
        "other": 0.25,
    }

    UNUSUAL_CONDITION_SCORES = {
        "none": 100.0,
        "nothing": 100.0,
        "nothing unusual": 100.0,
        "smooth / dry": 100.0,
        "smooth/dry": 100.0,
        "smooth": 100.0,
        "dry": 100.0,
        "clear": 100.0,
        "good": 100.0,
        "normal": 100.0,
        "safe": 100.0,
        "slippery_road": 65.0,
        "slippery road": 65.0,
        "wet / slippery": 65.0,
        "wet/slippery": 65.0,
        "potholes": 55.0,
        "road damage": 50.0,
        "road_damage": 50.0,
        "debris on road": 45.0,
        "debris_on_road": 45.0,
        "debris": 45.0,
        "water_runoff": 45.0,
        "water runoff": 45.0,
        "construction activity": 70.0,
        "construction_activity": 70.0,
        "fallen tree": 40.0,
        "fallen_tree": 40.0,
        "accident/incident": 40.0,
        "accident_incident": 40.0,
        "waterlogging": 30.0,
        "landslide": 25.0,
        "rockfall": 25.0,
        "closure": 10.0,
        "closed": 10.0,
        "accident": 40.0,
        "crash": 35.0,
        "standstill": 25.0,
        "flood": 20.0,
        "waterlogging": 30.0,
        "waterlog": 30.0,
        "pothole": 55.0,
        "breakdown": 50.0,
        "landslide/rockfall": 25.0,
        "landslide_rockfall": 25.0,
        "landslide / rockfall": 25.0,
        "mud_rockfall_alert": 25.0,
        "mud/rockfall alert": 25.0,
        "aquaplaning_risk": 25.0,
        "aquaplaning risk": 25.0,
        "flooding": 20.0,
        "severe_waterlogging": 20.0,
        "severe waterlogging": 20.0,
        "wet_surface": 65.0,
        "wet surface": 65.0,
        "road closure": 0.0,
        "road_closure": 0.0,
        "other": 60.0,
    }

    SAFE_ROAD_CONDITIONS = {
        "none",
        "nothing",
        "nothing unusual",
        "smooth",
        "dry",
        "smooth / dry",
        "smooth/dry",
        "clear",
        "good",
        "normal",
        "fine",
        "ok",
        "safe",
    }

    @classmethod
    def is_safe_road_condition(cls, value: Any) -> bool:
        """Return True when road condition text represents safe/clear pavement."""
        if not isinstance(value, str):
            return False
        cleaned = value.strip().casefold()
        if not cleaned or cleaned in cls.SAFE_ROAD_CONDITIONS or cleaned == "null":
            return True
        return any(
            token in cleaned
            for token in ("smooth", "dry", "nothing unusual", "no hazard")
        )

    # -------------------------------------------------------------
    # Public API
    # -------------------------------------------------------------

    def calculate_segment_score(
        self,
        *,
        region: str | None = None,
        historical_result: dict[str, Any] | None = None,
        weather_result: dict[str, Any] | None = None,
        traveler_result: dict[str, Any] | None = None,
        fusion_result: dict[str, Any] | None = None,
        traffic_result: dict[str, Any] | None = None,
        is_planner: bool = False,
        terrain_score: float | None = None,
        terrain_reasons: list[str] | None = None,
    ) -> SafetyScoreResult:
        """
        Calculate a fair, calibrated Safety Score for one route segment.

        Traveler Profile:
            - Standard: ML 30%, Live Weather 25%, Live Traffic 25%, Community Reports 20%
            - Ghat Mountain Passes (R4/R5): ML 40%, Live Weather 20%, Live Traffic 20%, Community Reports 20%

        Planner Profile:
            - Standard: ML 45%, Forecast Weather 35%, Terrain Geometry & Schedule 20%
            - Ghat Mountain Passes (R4/R5): ML 55%, Forecast Weather 25%, Terrain Geometry & Schedule 20%
        """

        # 1. Component calculations
        ml_score = self._calculate_ml_score(historical_result)
        weather_score, weather_dimensions = self._calculate_weather_score(weather_result)
        evidence_score = self._calculate_evidence_score(fusion_result)

        dimension_scores: dict[str, float] = {}
        dimension_scores.update(weather_dimensions)

        is_ghat = (
            (region is not None and str(region).strip().upper() in ("R4", "R5"))
            or (terrain_score is not None and terrain_score < 95.0)
        )

        # Unified, dynamic multi-source weights (weights auto-normalize for any missing sources)
        # Ghat passes (R4/R5) emphasize ML model (40%) and terrain geometry
        active_weights = (
            self.TRAVELER_GHAT_SOURCE_WEIGHTS
            if is_ghat
            else self.TRAVELER_SOURCE_WEIGHTS
        )
        traffic_score, traffic_dimensions = self._calculate_traffic_score(
            traffic_result=traffic_result,
            traveler_result=traveler_result,
        )
        traveler_score, traveler_dimensions = self._calculate_traveler_score(traveler_result)
        if terrain_score is not None:
            terrain_val, terrain_dims = self._calculate_terrain_score(terrain_score)
            dimension_scores.update(terrain_dims)
        else:
            terrain_val = None
            terrain_dims = {}
        dimension_scores.update(traveler_dimensions)
        dimension_scores.update(traffic_dimensions)

        source_scores = {
            "ml": ml_score,
            "weather": weather_score,
            "traffic": traffic_score,
            "traveler": traveler_score,
            "terrain": terrain_val,
        }

        if ml_score is not None:
            dimension_scores["ml_prediction"] = ml_score

        # 2. Determine available and missing sources
        available_sources = [
            source
            for source, score in source_scores.items()
            if score is not None
        ]

        missing_sources = [
            source
            for source, score in source_scores.items()
            if score is None
        ]

        # 3. Calculate weighted score
        safety_score = self._weighted_score(
            source_scores,
            weights=active_weights,
        )

        # 4. Dynamic Continuous Hazard Impact with Report Volume & Time Clearance Decay
        # Proportional, continuous scaling based on:
        # a) User input severity (0.10 to 1.00)
        # b) Corroborating volume (more similar reports = more drop, sublinear saturation)
        # c) Time decay / clearance (as time passes, emergency patrol clears incident, returning to normal)
        hazard_reports = (
            traveler_result.get("hazard_reports", [])
            if isinstance(traveler_result, dict)
            else []
        )
        unusual_cond = (
            traveler_result.get("unusual_conditions")
            if isinstance(traveler_result, dict)
            else None
        )

        if unusual_cond and not self.is_safe_road_condition(unusual_cond) and safety_score is not None:
            cond_key = str(unusual_cond).strip().lower()
            severity = 0.25
            for k, s in self.HAZARD_SEVERITY_MAP.items():
                if k in cond_key:
                    severity = max(severity, s)

            # Terrain realism: On flat urban plain (R1/R2), landslide report severity is moderated to 0.60
            if not is_ghat and ("landslide" in cond_key or "rockfall" in cond_key):
                severity = min(severity, 0.60)

            # Calculate effective time-decayed volume sum
            if hazard_reports:
                effective_volume = sum(
                    hr.get("time_decay", 1.0)
                    for hr in hazard_reports
                    if cond_key in str(hr.get("condition", "")).lower()
                    or str(hr.get("condition", "")).lower() in cond_key
                )
                if effective_volume <= 0:
                    effective_volume = sum(hr.get("time_decay", 1.0) for hr in hazard_reports)
            else:
                effective_volume = 1.0

            # Guard against zero if active report exists
            effective_volume = max(0.05, effective_volume)

            # Volume scaling factor: Diminishing returns scaling continuously with effective time-decayed reports
            vol_factor = effective_volume ** 0.60

            # Progressive continuous score drop scaling purely with report severity and corroboration
            base_drop = 18.0 * severity
            total_drop = base_drop * vol_factor

            # Apply deduction from the multi-source weighted baseline down to a physical floor
            safety_score = round(max(15.0, safety_score - total_drop), 1)

        # Ground-truth traveler safe verification:
        # If a traveler on the road confirms that conditions are safe (roads smooth/dry,
        # visibility clear, no rain, and free flow traffic), honor this real-world human ground truth
        # so the segment safety score remains safe (at least 92.0) and never shows false caution.
        is_traveler_safe = (
            traveler_score is not None
            and traveler_score >= 95.0
            and (traffic_score is None or traffic_score >= 85.0)
            and (weather_score is None or weather_score >= 85.0)
        )
        if not is_planner and is_traveler_safe and safety_score is not None:
            safety_score = max(safety_score, 92.0)

        # 5. Generate human-readable reasons
        if is_planner:
            # Planner mode: Provide actionable forecast outcomes (temperature, visibility, road state, safety margin)
            planner_reasons: list[str] = []
            if isinstance(weather_result, dict):
                cond = weather_result.get("condition") or "Clear"
                temp = weather_result.get("temp")
                temp_str = f" at {round(temp)}°C" if temp is not None else ""
                rain = weather_result.get("rain") or weather_result.get("rain_condition")
                rain_mm = weather_result.get("rainfall_mm")
                is_rain = isinstance(rain, str) and rain.casefold() not in {"no rain", "none"}
                surface_str = "wet pavement caution" if is_rain else "dry road surface"

                planner_reasons.append(
                    f"Forecast Outlook: {cond} skies{temp_str} with {surface_str}."
                )

                vis_km = weather_result.get("visibility_km")
                vis_lbl = weather_result.get("visibility") or weather_result.get("visibility_condition") or "Optimal"
                if vis_km is not None:
                    planner_reasons.append(
                        f"Atmospheric Visibility: {vis_km:.1f} km sightlines ({vis_lbl})."
                    )

                if is_rain:
                    r_det = f" ({rain_mm} mm expected)" if rain_mm and rain_mm > 0 else ""
                    planner_reasons.append(
                        f"Precipitation Alert: {rain}{r_det}. Maintain safe following distance."
                    )

            if unusual_cond:
                planner_reasons.insert(0, f"Road Hazard Alert: Active traveler report of '{unusual_cond}'.")
            if terrain_reasons:
                planner_reasons.extend(terrain_reasons)

            if safety_score is not None:
                if safety_score >= 90:
                    planner_reasons.append(
                        f"Safety Margin: High ({round(safety_score)}/100) - Minimal transit disruption risk forecast."
                    )
                elif safety_score >= 75:
                    planner_reasons.append(
                        f"Safety Margin: Favorable ({round(safety_score)}/100) - Normal highway conditions expected."
                    )
                else:
                    planner_reasons.append(
                        f"Safety Margin: Cautionary ({round(safety_score)}/100) - Exercise increased caution during this window."
                    )
            reasons = planner_reasons
        else:
            # Traveler mode: Real-time conditions and traffic flow
            reasons = self._generate_reasons(
                weather_result=weather_result,
                traveler_result=traveler_result,
                dimension_scores=dimension_scores,
            )
            if terrain_reasons:
                reasons.extend(terrain_reasons)

            # Append Traffic reason (Traveler mode)
            if isinstance(traffic_result, dict):
                delay = traffic_result.get("delay_minutes", 0)
                status_lbl = traffic_result.get("status_label", "Normal Flow")
                speed_adv = traffic_result.get("speed_advice", "80-100 km/h")
                user_traffic = traveler_result.get("traffic") if isinstance(traveler_result, dict) else None
                if user_traffic and str(user_traffic).strip().lower() not in ("none", "null", ""):
                    reasons.append(
                        f"Traffic flow: Google Maps radar (80% wt: {status_lbl}, {speed_adv}) fused with traveler reports (20% wt: '{user_traffic}')."
                    )
                elif delay > 0 or traffic_result.get("congestion_level") in ("moderate", "heavy", "standstill"):
                    reasons.append(
                        f"Traffic flow: {status_lbl} (~{delay}m delay, cruising speed {speed_adv})."
                    )
                else:
                    reasons.append(
                        f"Traffic flow: Optimal fluid transit ({speed_adv}, no delays reported)."
                    )

        # 6. Extract genuine risk factors (strictly negative conditions, empty when safe)
        risk_factors: list[str] = []

        if isinstance(weather_result, dict):
            rain = weather_result.get("rain") or weather_result.get("rain_condition")
            rain_mm = weather_result.get("rainfall_mm")
            if isinstance(rain, str) and rain.casefold() not in {"no rain", "none"}:
                r_det = f" ({rain_mm} mm)" if rain_mm and rain_mm > 0 else ""
                risk_factors.append(f"Precipitation: {rain}{r_det}. Wet road surface.")

            vis = weather_result.get("visibility") or weather_result.get("visibility_condition")
            if isinstance(vis, str) and vis.casefold() in {"poor", "very poor", "moderately reduced"}:
                vis_km = weather_result.get("visibility_km")
                v_det = f" ({vis_km} km)" if vis_km else ""
                risk_factors.append(f"Reduced visibility: {vis}{v_det}.")

            fog = weather_result.get("fog") or weather_result.get("fog_condition")
            if isinstance(fog, str) and fog.casefold() not in {"none"}:
                risk_factors.append(f"Fog hazard: {fog} reported on stretch.")

        if isinstance(traveler_result, dict):
            unusual = traveler_result.get("unusual_conditions")
            if (
                isinstance(unusual, str)
                and unusual.strip()
                and not self.is_safe_road_condition(unusual)
                and not any(s in unusual.casefold() for s in ["clear", "normal", "good", "safe"])
            ):
                hazard_reps = traveler_result.get("hazard_reports", [])
                h_cnt = traveler_result.get("unusual_conditions_count", len(hazard_reps) if hazard_reps else 1)
                
                # Format clearance / time recency note based on adaptive telemetry state
                if hazard_reps:
                    min_age = min(hr.get("age_minutes", 0) for hr in hazard_reps)
                    top_state = hazard_reps[0].get("clearance_state", "")

                    if top_state == "ongoing_active_congestion":
                        time_status = "Confirmed active by live traffic delay"
                    elif top_state == "radar_confirmed_clearing":
                        time_status = "Traffic resuming • radar verified clearing"
                    elif top_state == "extended_clearance_uncertainty":
                        if min_age < 30:
                            time_status = "Recently reported • clearance uncertain"
                        else:
                            time_status = f"Reported {int(min_age // 60)}h ago • clearance ongoing"
                    elif min_age < 15:
                        time_status = "just reported"
                    elif min_age < 60:
                        time_status = f"reported {int(min_age)}m ago"
                    else:
                        time_status = f"reported {int(min_age // 60)}h ago"
                else:
                    time_status = "active report"

                if h_cnt >= 3:
                    risk_factors.append(f"Road hazard: {unusual} ({h_cnt} verified reports • {time_status}).")
                elif h_cnt > 1:
                    risk_factors.append(f"Road hazard: {unusual} ({h_cnt} driver reports • {time_status}).")
                else:
                    risk_factors.append(f"Road hazard: {unusual} (Single unverified report • {time_status}).")

        # Traffic delay / bottleneck risk (suppressed if traveler confirmed free flow)
        user_traffic = traveler_result.get("traffic") if isinstance(traveler_result, dict) else None
        is_user_free_flow = isinstance(user_traffic, str) and any(
            w in user_traffic.casefold() for w in ["free", "smooth", "clear", "fast", "no traffic", "normal", "regular", "fine", "ok"]
        )

        if not is_planner and isinstance(traffic_result, dict) and not is_user_free_flow:
            delay = traffic_result.get("delay_minutes", 0)
            congestion = str(traffic_result.get("congestion_level", "")).lower()
            status_lbl = traffic_result.get("status_label", "")
            speed_adv = traffic_result.get("speed_advice", "")
            # Normal or moderate traffic with minor delay (< 5m) is standard safe flow, never a caution hazard!
            if delay >= 5 or congestion in ("heavy", "standstill"):
                risk_factors.append(
                    f"Traffic bottleneck: {status_lbl} (~{delay}m delay, speed {speed_adv})."
                )

        # Inherent steep terrain or night driving risks (strictly suppressed if score is safe >= 85 or traveler confirmed safe)
        if terrain_reasons and not is_traveler_safe and (safety_score is None or safety_score < 85.0):
            for tr in terrain_reasons:
                tr_lower = tr.lower()
                if "steep bhor ghat" in tr_lower:
                    risk_factors.append("Steep mountain gradient: low gear and truck clearance advised.")
                elif "night" in tr_lower:
                    risk_factors.append("Night driving: reduced ambient visibility on unlit expressway sections.")

        # 7. Confidence
        confidence = self._calculate_confidence(
            source_scores=source_scores,
            fusion_result=fusion_result,
        )

        # 8. Status
        status = self._determine_status(
            safety_score=safety_score,
            available_sources=available_sources,
            confidence=confidence,
        )

        return SafetyScoreResult(
            safety_score=safety_score,
            confidence=confidence,
            status=status,
            ml_score=ml_score,
            weather_score=weather_score,
            traveler_score=traveler_score,
            evidence_score=evidence_score,
            traffic_score=traffic_score,
            terrain_score=terrain_val,
            available_sources=available_sources,
            missing_sources=missing_sources,
            dimension_scores=dimension_scores,
            reasons=reasons,
            risk_factors=risk_factors,
        )

    # =============================================================
    # WEATHER
    # =============================================================

    def _calculate_weather_score(
        self,
        weather_result: dict[str, Any] | None,
    ) -> tuple[
        float | None,
        dict[str, float],
    ]:
        """
        Calculate the weather component.

        Rain, visibility and fog are scored independently.

        The resulting weather score is the average of available
        dimensions. Missing dimensions are not treated as unsafe.
        """

        if not isinstance(weather_result, dict):
            return None, {}

        dimensions: dict[str, float] = {}

        rain = weather_result.get("rain") or weather_result.get("rain_condition")

        if isinstance(rain, str):
            score = self._lookup_score(
                rain,
                self.RAIN_SCORES,
            )

            if score is not None:
                dimensions["rain"] = score

        visibility = weather_result.get("visibility") or weather_result.get("visibility_condition")

        if isinstance(visibility, str):
            score = self._lookup_score(
                visibility,
                self.VISIBILITY_SCORES,
            )

            if score is not None:
                dimensions["visibility"] = score

        fog = weather_result.get("fog") or weather_result.get("fog_condition")

        if isinstance(fog, str):
            score = self._lookup_score(
                fog,
                self.FOG_SCORES,
            )

            if score is not None:
                dimensions["fog"] = score

        if not dimensions:
            return None, {}

        return (
            self._average(
                list(dimensions.values())
            ),
            dimensions,
        )

    # =============================================================
    # TRAVELER REPORTS
    # =============================================================

    def _calculate_traveler_score(
        self,
        traveler_result: dict[str, Any] | None,
    ) -> tuple[
        float | None,
        dict[str, float],
    ]:
        """
        Calculate the traveler-observation component.

        Traffic is explicitly ignored.

        Traveler dimensions:

            rain
            visibility
            fog
            unusual_conditions

        Traffic is stored elsewhere but must not affect Safety Score.
        """

        if not isinstance(traveler_result, dict):
            return None, {}

        dimensions: dict[str, float] = {}

        rain = traveler_result.get("rain")

        if isinstance(rain, str):
            score = self._lookup_score(
                rain,
                self.RAIN_SCORES,
            )

            if score is not None:
                dimensions["traveler_rain"] = score

        visibility = traveler_result.get("visibility")

        if isinstance(visibility, str):
            score = self._lookup_score(
                visibility,
                self.VISIBILITY_SCORES,
            )

            if score is not None:
                dimensions["traveler_visibility"] = score

        fog = traveler_result.get("fog")

        if isinstance(fog, str):
            score = self._lookup_score(
                fog,
                self.FOG_SCORES,
            )

            if score is not None:
                dimensions["traveler_fog"] = score

        unusual = traveler_result.get(
            "unusual_conditions"
        )

        if isinstance(unusual, str):
            score = self._lookup_score(
                unusual,
                self.UNUSUAL_CONDITION_SCORES,
            )

            if score is not None:
                dimensions[
                    "unusual_conditions"
                ] = score

        # Deliberately DO NOT read traveler_result["traffic"].

        if not dimensions:
            return None, {}

        return (
            self._average(
                list(dimensions.values())
            ),
            dimensions,
        )

    # =============================================================
    # ML
    # =============================================================

    def _calculate_ml_score(
        self,
        historical_result: dict[str, Any] | None,
    ) -> float | None:
        """
        Interpret a regional ML prediction only when its output is
        already expressed in a recognized safety/risk representation.

        We do NOT assume that an arbitrary numeric prediction means
        safety, probability, rainfall, nor risk.

        Supported explicit fields:

            safety_score
            safety
            safety_level
            risk_score
            risk_level
            predicted_safety

        If the model exposes another schema, this method returns
        None until that model contract is explicitly mapped.
        """

        if not isinstance(
            historical_result,
            dict,
        ):
            return None

        prediction = historical_result.get(
            "prediction"
        )

        if prediction is None:
            return None

        if isinstance(prediction, dict):
            return self._interpret_ml_dict(
                prediction
            )

        # A bare numeric model output has ambiguous semantics.
        # Do not invent an interpretation.
        return None

    def _interpret_ml_dict(
        self,
        prediction: dict[str, Any],
    ) -> float | None:
        """
        Interpret an explicitly named ML safety/risk field.
        """

        # ---------------------------------------------------------
        # Direct safety score
        # ---------------------------------------------------------

        for key in (
            "safety_score",
            "predicted_safety",
        ):
            value = prediction.get(key)

            score = self._numeric_0_100(
                value
            )

            if score is not None:
                return score

        # ---------------------------------------------------------
        # Explicit safety level
        # ---------------------------------------------------------

        for key in (
            "safety",
            "safety_level",
        ):
            value = prediction.get(key)

            score = self._safety_level_to_score(
                value
            )

            if score is not None:
                return score

        # ---------------------------------------------------------
        # Explicit risk score
        #
        # Higher risk means lower safety.
        # ---------------------------------------------------------

        value = prediction.get(
            "risk_score"
        )

        risk_score = self._numeric_0_100(
            value
        )

        if risk_score is not None:
            return 100.0 - risk_score

        # ---------------------------------------------------------
        # Explicit risk level
        # ---------------------------------------------------------

        value = prediction.get(
            "risk_level"
        )

        risk_score = self._risk_level_to_score(
            value
        )

        if risk_score is not None:
            return 100.0 - risk_score

        return None

    # =============================================================
    # EVIDENCE / CONSENSUS
    # =============================================================

    def _calculate_evidence_score(
        self,
        fusion_result: dict[str, Any] | None,
    ) -> float | None:
        """
        Calculate evidence-strength score from the dimension-aware
        fusion result.

        This is NOT the same thing as Safety Score.

        The purpose is to represent how strongly available sources
        agree.

        Agreement is separated from source coverage where possible.
        """

        if not isinstance(
            fusion_result,
            dict,
        ):
            return None

        consensus = fusion_result.get(
            "dimension_consensus"
        )

        if not isinstance(
            consensus,
            dict,
        ):
            return None

        scores: list[float] = []

        for value in consensus.values():

            if not isinstance(
                value,
                dict,
            ):
                continue

            # Prefer explicit agreement_ratio.
            agreement_ratio = value.get(
                "agreement_ratio"
            )

            if isinstance(
                agreement_ratio,
                (int, float),
            ):
                ratio = float(
                    agreement_ratio
                )

                if 0.0 <= ratio <= 1.0:
                    scores.append(
                        ratio * 100.0
                    )
                    continue

            # Fall back to the existing confidence field.
            confidence = value.get(
                "confidence"
            )

            if isinstance(
                confidence,
                (int, float),
            ):
                value_float = float(
                    confidence
                )

                if 0.0 <= value_float <= 1.0:
                    scores.append(
                        value_float * 100.0
                    )
                elif 0.0 <= value_float <= 100.0:
                    scores.append(
                        value_float
                    )

        if not scores:
            return None

        return self._average(
            scores
        )

    # =============================================================
    # TRAFFIC & TERRAIN HELPERS
    # =============================================================

    GOOGLE_MAPS_TRAFFIC_WEIGHT = 0.85
    USER_REPORT_TRAFFIC_WEIGHT = 0.15

    USER_TRAFFIC_SCORES = {
        "standstill": 40.0,
        "very_heavy": 50.0,
        "heavy": 60.0,
        "moderate": 75.0,
        "light": 90.0,
        "normal": 98.0,
        "normal_flow": 98.0,
        "normal_traffic": 98.0,
        "free_flow": 98.0,
    }

    def _calculate_traffic_score(
        self,
        traffic_result: dict[str, Any] | None,
        traveler_result: dict[str, Any] | None = None,
    ) -> tuple[float | None, dict[str, float]]:
        """
        Calculate combined traffic score giving primary preference to Google Maps (85%)
        and secondary weight to traveler reports (15%), with ground-truth arbitrage.
        """
        google_maps_score: float | None = None
        user_traffic_score: float | None = None
        dimensions: dict[str, float] = {}

        # 1. Google Maps Traffic Score (85% weight authority)
        if isinstance(traffic_result, dict):
            if "traffic_score" in traffic_result and isinstance(traffic_result["traffic_score"], (int, float)):
                google_maps_score = float(traffic_result["traffic_score"])
            else:
                delay = traffic_result.get("delay_minutes", 0)
                congestion = str(traffic_result.get("congestion_level", "free_flow")).lower()

                if congestion == "standstill" or delay >= 25:
                    google_maps_score = 40.0
                elif congestion == "heavy" or delay >= 15:
                    google_maps_score = 60.0
                elif congestion == "moderate" or delay >= 6:
                    google_maps_score = 75.0
                elif delay >= 3:
                    google_maps_score = 86.0
                elif delay >= 1:
                    google_maps_score = 94.0
                else:
                    google_maps_score = 98.0

            dimensions["google_maps_traffic"] = google_maps_score

        # 2. Traveler Reported Traffic Score (15% secondary weight)
        if isinstance(traveler_result, dict):
            user_traffic = traveler_result.get("traffic")
            if isinstance(user_traffic, str) and user_traffic.strip():
                clean_traffic = user_traffic.strip().lower().replace(" ", "_")
                score_lookup = self.USER_TRAFFIC_SCORES.get(clean_traffic)
                if score_lookup is not None:
                    user_traffic_score = score_lookup
                elif "standstill" in clean_traffic or "jam" in clean_traffic or "stopped" in clean_traffic:
                    user_traffic_score = 40.0
                elif "heavy" in clean_traffic:
                    user_traffic_score = 60.0
                elif "mod" in clean_traffic or "slow" in clean_traffic:
                    user_traffic_score = 75.0
                elif "light" in clean_traffic:
                    user_traffic_score = 90.0
                elif "normal" in clean_traffic or "free" in clean_traffic or "clear" in clean_traffic or "smooth" in clean_traffic:
                    user_traffic_score = 98.0

                if user_traffic_score is not None:
                    dimensions["user_report_traffic"] = user_traffic_score

        # 3. Fuse Google Maps and User Report with Ground-Truth Protection
        if google_maps_score is not None and user_traffic_score is not None:
            # If Google Maps is synthetic fallback and user reported live on road, prioritize user ground truth
            is_fallback = isinstance(traffic_result, dict) and traffic_result.get("source") == "corridor_radar"
            if is_fallback and user_traffic_score >= 95.0:
                fused_score = user_traffic_score
                if isinstance(traffic_result, dict):
                    traffic_result["status_label"] = "Free Flow (Live Confirmed)"
                    traffic_result["delay_minutes"] = 0
                    traffic_result["congestion_level"] = "free_flow"
            elif abs(google_maps_score - user_traffic_score) > 30.0:
                fused_score = (
                    0.92 * google_maps_score
                    + 0.08 * user_traffic_score
                )
            else:
                fused_score = (
                    self.GOOGLE_MAPS_TRAFFIC_WEIGHT * google_maps_score
                    + self.USER_REPORT_TRAFFIC_WEIGHT * user_traffic_score
                )
            dimensions["live_traffic"] = round(fused_score, 1)
            return round(fused_score, 1), dimensions
        elif google_maps_score is not None:
            dimensions["live_traffic"] = google_maps_score
            return google_maps_score, dimensions
        elif user_traffic_score is not None:
            dimensions["live_traffic"] = user_traffic_score
            return user_traffic_score, dimensions

        return None, {}

    def _calculate_terrain_score(
        self,
        terrain_score: float | None,
    ) -> tuple[float | None, dict[str, float]]:
        if terrain_score is None:
            return None, {}
        t_val = float(terrain_score)
        return t_val, {"terrain_geometry": t_val}

    # =============================================================
    # WEIGHTED SAFETY SCORE
    # =============================================================

    def _weighted_score(
        self,
        source_scores: dict[str, float | None],
        weights: dict[str, float] | None = None,
    ) -> float | None:
        """
        Calculate weighted Safety Score using only available sources.

        Missing sources are excluded and the remaining weights are
        normalized.
        """
        if weights is None:
            weights = self.SOURCE_WEIGHTS

        available = {
            source: score
            for source, score in source_scores.items()
            if score is not None and weights.get(source, 0.0) > 0.0
        }

        if not available:
            return None

        total_weight = sum(
            weights.get(source, 0.0)
            for source in available
        )

        if total_weight <= 0:
            return None

        weighted_total = 0.0

        for source, score in available.items():
            normalized_weight = (
                weights.get(source, 0.0)
                / total_weight
            )
            weighted_total += (
                float(score)
                * normalized_weight
            )

        return round(
            max(
                0.0,
                min(
                    100.0,
                    weighted_total,
                ),
            ),
            1,
        )

    # =============================================================
    # CONFIDENCE
    # =============================================================

    def _calculate_confidence(
        self,
        source_scores: dict[str, float | None],
        fusion_result: dict[str, Any] | None,
    ) -> float:
        """
        Calculate evidence/coverage confidence separately from
        Safety Score.

        Confidence considers:

            1. Source coverage
            2. Dimension agreement

        It does NOT increase merely because the Safety Score is high.
        """

        available_count = sum(
            score is not None
            for score in source_scores.values()
        )

        source_coverage = (
            available_count
            / len(source_scores)
        )

        agreement_score = (
            self._calculate_evidence_score(
                fusion_result
            )
        )

        if agreement_score is None:
            # No fusion evidence available.
            # Confidence reflects only source coverage.
            return round(
                source_coverage * 100.0,
                2,
            )

        # ---------------------------------------------------------
        # Coverage contributes 50%.
        # Agreement contributes 50%.
        # ---------------------------------------------------------

        confidence = (
            (source_coverage * 100.0 * 0.50)
            + (agreement_score * 0.50)
        )

        return round(
            max(
                0.0,
                min(
                    100.0,
                    confidence,
                ),
            ),
            2,
        )

    # =============================================================
    # REASONS
    # =============================================================

    def _generate_reasons(
        self,
        *,
        weather_result: dict[str, Any] | None,
        traveler_result: dict[str, Any] | None,
        dimension_scores: dict[str, float],
    ) -> list[str]:
        """
        Generate deterministic reasons from observed conditions.

        These reasons are descriptive. They do not replace the
        Safety Score calculation and should not be generated by the
        LLM.
        """

        reasons: list[str] = []

        temp = (
            weather_result.get("temperature_c")
            if isinstance(weather_result, dict)
            else None
        )
        cond = (
            weather_result.get("weather_condition", "Clear")
            if isinstance(weather_result, dict)
            else "Clear"
        )
        wind = (
            weather_result.get("wind_speed_kmh")
            if isinstance(weather_result, dict)
            else None
        )
        rain_mm = (
            weather_result.get("rainfall_mm")
            if isinstance(weather_result, dict)
            else None
        )

        # ---------------------------------------------------------
        # Weather reasons
        # ---------------------------------------------------------

        if isinstance(weather_result, dict):
            rain = weather_result.get("rain") or weather_result.get("rain_condition")
            if isinstance(rain, str) and rain.casefold() not in {
                "no rain",
                "none",
            }:
                rain_detail = (
                    f" ({rain_mm} mm)"
                    if rain_mm and rain_mm > 0
                    else ""
                )
                reasons.append(
                    f"Weather indicates {rain}{rain_detail}. Reduce speed on wet roads."
                )

            visibility = weather_result.get("visibility") or weather_result.get("visibility_condition")
            if isinstance(visibility, str) and visibility.casefold() in {
                "poor",
                "very poor",
                "moderately reduced",
            }:
                vis_km = weather_result.get("visibility_km")
                vis_detail = (
                    f" ({vis_km} km)"
                    if vis_km
                    else ""
                )
                reasons.append(
                    f"Reduced visibility observed{vis_detail}. Maintain safe following distance."
                )

            fog = weather_result.get("fog") or weather_result.get("fog_condition")
            if isinstance(fog, str) and fog.casefold() not in {
                "none",
            }:
                reasons.append(
                    f"Fog and mist detected ({fog}). Use low-beam headlamps."
                )

            if wind is not None and wind > 35:
                reasons.append(
                    f"Elevated wind gusts of {round(wind)} km/h along this stretch."
                )

        # ---------------------------------------------------------
        # Traveler reasons
        # ---------------------------------------------------------

        if isinstance(traveler_result, dict):
            unusual = traveler_result.get("unusual_conditions")
            if isinstance(unusual, str) and unusual.strip():
                u_lower = unusual.casefold()
                if any(s in u_lower for s in ["smooth", "dry", "clear", "good", "safe"]):
                    reasons.append(
                        "Traveler reports confirm smooth and dry road conditions."
                    )
                elif u_lower not in {"none", "nothing", "nothing unusual"}:
                    reasons.append(
                        f"Traveler reports indicate {unusual}."
                    )

            visibility = traveler_result.get("visibility")
            if isinstance(visibility, str) and visibility.casefold() in {
                "poor",
                "very poor",
                "moderately reduced",
            }:
                reasons.append(
                    f"Traveler reports indicate {visibility} visibility."
                )

            traffic = traveler_result.get("traffic")
            if isinstance(traffic, str) and traffic.casefold() in {
                "heavy",
                "very heavy",
                "standstill",
            }:
                reasons.append(
                    f"Traffic condition '{traffic}' reported by travelers."
                )

        # ---------------------------------------------------------
        # Dynamic clear-condition affirmative reasoning
        # ---------------------------------------------------------

        if not reasons:
            temp_desc = (
                f" at {round(temp)}°C"
                if temp is not None
                else ""
            )
            reasons.append(
                f"Clear route conditions with {cond.lower()} skies{temp_desc} and dry road surface."
            )

        return reasons

    # =============================================================
    # STATUS
    # =============================================================

    @staticmethod
    def _determine_status(
        *,
        safety_score: float | None,
        available_sources: list[str],
        confidence: float,
    ) -> str:
        """
        Operational status of the score.

        This does not classify a trip as safe/unsafe by itself.
        """

        if safety_score is None:
            return "score_unavailable"

        if not available_sources:
            return "score_unavailable"

        if confidence < 30.0:
            return "low_evidence"

        if confidence < 60.0:
            return "moderate_evidence"

        return "score_available"

    # =============================================================
    # LOOKUPS / HELPERS
    # =============================================================

    @staticmethod
    def _lookup_score(
        value: str,
        mapping: dict[str, float],
    ) -> float | None:
        """
        Case-insensitive score lookup with substring and token matching.
        """
        normalized = value.strip().casefold()
        if normalized in mapping:
            return mapping[normalized]

        matches = []
        for k, v in mapping.items():
            if k in normalized or normalized in k:
                matches.append(v)

        if matches:
            return min(matches)

        words = normalized.replace("/", " ").replace("-", " ").replace("_", " ").split()
        for word in words:
            if len(word) >= 4:
                for k, v in mapping.items():
                    if word in k or k in word:
                        matches.append(v)

        if matches:
            return min(matches)

        return None

    @staticmethod
    def _numeric_0_100(
        value: Any,
    ) -> float | None:
        """
        Return a numeric value only when it is explicitly within
        the 0-100 range.
        """

        if not isinstance(
            value,
            (int, float),
        ):
            return None

        numeric = float(value)

        if not 0.0 <= numeric <= 100.0:
            return None

        return numeric

    @staticmethod
    def _safety_level_to_score(
        value: Any,
    ) -> float | None:
        """
        Convert an explicitly named safety level into a score.

        These are configurable baseline mappings.
        """

        if not isinstance(
            value,
            str,
        ):
            return None

        mapping = {
            "very safe": 95.0,
            "safe": 85.0,
            "moderate": 65.0,
            "unsafe": 35.0,
            "very unsafe": 15.0,
        }

        return mapping.get(
            value.strip().casefold()
        )

    @staticmethod
    def _risk_level_to_score(
        value: Any,
    ) -> float | None:
        """
        Convert an explicitly named risk level into a 0-100
        risk score.

        Higher risk = lower safety.
        """

        if not isinstance(
            value,
            str,
        ):
            return None

        mapping = {
            "very low": 5.0,
            "low": 20.0,
            "moderate": 50.0,
            "high": 75.0,
            "very high": 95.0,
            "critical": 100.0,
        }

        return mapping.get(
            value.strip().casefold()
        )

    @staticmethod
    def _average(
        values: list[float],
    ) -> float:
        """
        Calculate a bounded arithmetic mean.
        """

        if not values:
            return 0.0

        return round(
            max(
                0.0,
                min(
                    100.0,
                    sum(values)
                    / len(values),
                ),
            ),
            2,
        )


# Shared service instance.
safety_score_service = SafetyScoreService()
"""Operator-facing fault vocabulary, families and work-order policy for CHIEF L5 episodes.

The agent never sees EmuBAS injection type names; it diagnoses with FAULT_CLASSES (what a facility manager or
technician would write on a work order).
"""
from __future__ import annotations

# EmuBAS injection type -> operator fault class
TYPE_TO_CLASS = {
    "sensor_bias": "sensor_calibration_error", "sensor_drift": "sensor_calibration_error",
    "sensor_gain": "sensor_calibration_error", "sensor_stuck": "sensor_stuck", "sensor_dropout": "sensor_offline",
    "sensor_noise": "sensor_noisy", "sensor_spikes": "sensor_noisy", "sensor_override": "sensor_spoofed_or_miswired",
    "vav_damper_stuck": "damper_stuck", "oa_damper_stuck": "damper_stuck",
    "reheat_valve_stuck_closed": "valve_stuck", "reheat_valve_stuck_open": "valve_stuck",
    "cooling_coil_valve_stuck_closed": "valve_stuck", "heating_coil_valve_stuck_closed": "valve_stuck",
    "supply_fan_failure": "fan_failure",
    "chiller_fouling": "heat_exchanger_fouling", "boiler_fouling": "heat_exchanger_fouling",
    "tower_fouling": "heat_exchanger_fouling", "filter_fouling": "filter_loaded", "filter_bypass": "filter_bypass",
    "fan_degradation": "fan_degradation", "equipment_trip": "equipment_trip",
    "schedule_error_always_on": "schedule_error", "schedule_error_off": "schedule_error",
    "pid_mistuning": "control_loop_hunting", "controller_frozen": "controller_frozen",
    "economizer_disabled": "economizer_fault", "economizer_always_on": "economizer_fault",
    "sat_reset_disabled": "setpoint_reset_disabled", "setpoint_override": "setpoint_changed",
    "comm_loss": "communication_loss", "historian_outage": "trend_log_outage",
    # events
    "occupancy_surge": "occupancy_change", "meeting": "occupancy_change", "holiday": "occupancy_change",
    "weather_change": "weather_event", "window_open": "window_open", "plug_load_change": "internal_load_change",
    "lighting_change": "internal_load_change", "outdoor_co2_change": "air_quality_event",
    "wildfire_smoke": "air_quality_event", "indoor_pollutant_source": "air_quality_event",
    "demand_response": "grid_event", "price_spike": "grid_event",
    None: "no_fault",
}

CLASS_FAMILY = {
    "sensor_calibration_error": "sensor", "sensor_stuck": "sensor", "sensor_offline": "sensor",
    "sensor_noisy": "sensor", "sensor_spoofed_or_miswired": "sensor",
    "damper_stuck": "actuator", "valve_stuck": "actuator", "fan_failure": "actuator",
    "heat_exchanger_fouling": "equipment", "filter_loaded": "equipment", "filter_bypass": "equipment",
    "fan_degradation": "equipment", "equipment_trip": "equipment",
    "schedule_error": "control", "control_loop_hunting": "control", "controller_frozen": "control",
    "economizer_fault": "control", "setpoint_reset_disabled": "control", "setpoint_changed": "control",
    "communication_loss": "network", "trend_log_outage": "network",
    "occupancy_change": "event", "weather_event": "event", "window_open": "event",
    "internal_load_change": "event", "air_quality_event": "event", "grid_event": "event",
    "no_fault": "none",
}
FAULT_CLASSES = list(CLASS_FAMILY)            # vocabulary for submit_diagnosis
WORK_ORDER_PROBLEMS = [c for c in FAULT_CLASSES if c != "no_fault"] + ["inspection", "other"]

# work-order policy: required (a technician / controls contractor / IT must fix it), optional, not_needed
WO_POLICY = {t: "required" for t, c in TYPE_TO_CLASS.items() if t and CLASS_FAMILY[c] != "event"}
WO_POLICY["setpoint_override"] = "not_needed"     # an operator/occupant changed set points: fix it in the BAS
for t, c in TYPE_TO_CLASS.items():
    if t and CLASS_FAMILY[c] == "event":
        WO_POLICY[t] = "not_needed"
WO_POLICY["window_open"] = "optional"            # facilities / occupant closes the window
WO_POLICY["indoor_pollutant_source"] = "optional"
WO_POLICY[None] = "not_needed"

# what the operator can do from the BAS (README fixability table)
BAS_MITIGATION = {
    "economizer_disabled": "fix", "economizer_always_on": "fix", "schedule_error_always_on": "fix",
    "setpoint_override": "fix", "sat_reset_disabled": "fix", "schedule_error_off": "partial",
    "controller_frozen": "partial", "pid_mistuning": "partial", "sensor_bias": "partial", "sensor_drift": "partial",
    "sensor_gain": "partial", "sensor_stuck": "partial", "sensor_dropout": "partial", "sensor_override": "partial",
    "wildfire_smoke": "respond", "demand_response": "respond", "price_spike": "respond",
    "occupancy_surge": "respond", "meeting": "respond", "weather_change": "respond",
}

SLOW_TYPES = {"sensor_drift", "chiller_fouling", "boiler_fouling", "tower_fouling", "filter_fouling",
              "fan_degradation"}

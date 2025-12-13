import fastf1
import pandas as pd
import numpy as np
import os
from typing import List, Dict, Any, Optional

# Setup cache
CACHE_DIR = os.path.join(os.getcwd(), 'cache')
if not os.path.exists(CACHE_DIR):
    os.makedirs(CACHE_DIR)

fastf1.Cache.enable_cache(CACHE_DIR)

class FastF1Service:
    def __init__(self):
        self.current_session = None
        self.year = None
        self.event_id = None
        self.session_id = None

    def get_years(self) -> List[int]:
        # FastF1 supports data from 2018 onwards reliably for telemetry, but basics go back further.
        # Let's return a sensible range.
        return list(range(2018, 2026))

    def get_events(self, year: int) -> List[Dict[str, Any]]:
        schedule = fastf1.get_event_schedule(year)
        events = []
        for _, row in schedule.iterrows():
            events.append({
                "RoundNumber": row["RoundNumber"],
                "Country": row["Country"],
                "Location": row["Location"],
                "OfficialEventName": row["OfficialEventName"],
                "EventDate": row["EventDate"].isoformat(),
                "EventName": row["EventName"] # Usually "Bahrain Grand Prix" etc
            })
        return events

    def get_sessions(self, year: int, event_identifier: str) -> List[str]:
        # Usually standard: FP1, FP2, FP3, Qualifying, Race, Sprint
        # FastF1 doesn't have a simple "list sessions" without loading, 
        # but we can infer or return standard list. 
        # Better: use get_event to see what's available if possible, or just return standard list.
        # For simplicity, we can return the standard set, but let's try to be smart.
        try:
            event = fastf1.get_event(year, event_identifier)
            sessions = []
            # Check for standard attributes
            for s in ['Session1', 'Session2', 'Session3', 'Session4', 'Session5']:
                if hasattr(event, s) and getattr(event, s):
                    sessions.append(getattr(event, s))
            return sessions
        except Exception as e:
            # Fallback
            return ["Practice 1", "Practice 2", "Practice 3", "Qualifying", "Race"]

    def load_session(self, year: int, event_identifier: str | int, session_type: str):
        # session_type e.g. 'R', 'Q', 'FP1'
        # Map friendly names to identifiers if needed, but FastF1 is smart.
        try:
            self.current_session = fastf1.get_session(year, event_identifier, session_type)
            self.current_session.load()
            self.year = year
            self.event_id = event_identifier
            self.session_id = session_type
            return True
        except Exception as e:
            print(f"Error loading session: {e}")
            return False

    def get_drivers(self) -> List[Dict[str, Any]]:
        if not self.current_session:
            raise ValueError("Session not loaded")
        
        drivers = []
        for drv_id in self.current_session.drivers:
            drv = self.current_session.get_driver(drv_id)
            drivers.append({
                "DriverId": drv_id,
                "Abbreviation": drv["Abbreviation"],
                "Name": drv["FullName"],
                "TeamName": drv["TeamName"],
                "TeamColor": f"#{drv['TeamColor']}" if drv['TeamColor'] else "#000000",
                "HeadshotUrl": drv["HeadshotUrl"]
            })
        return drivers

    def get_circuit_info(self):
        if not self.current_session:
             raise ValueError("Session not loaded")
        # Could return track map data here or just basic info
        return {
            "name": self.current_session.event.Location,
            "country": self.current_session.event.Country
        }

    def get_lap_times(self, driver_ids: List[str] = None):
        if not self.current_session:
            raise ValueError("Session not loaded")
        
        laps = self.current_session.laps
        if driver_ids:
            laps = laps.pick_drivers(driver_ids)
        
        # Clean data: only valid laps
        laps = laps.pick_quicklaps()
        
        data = []
        for _, lap in laps.iterrows():
            data.append({
                "Driver": lap["Driver"],
                "LapNumber": lap["LapNumber"],
                "LapTime": lap["LapTime"].total_seconds(),
                "Compound": lap["Compound"],
                "TyreLife": lap["TyreLife"]
            })
        return data

    def get_telemetry(self, driver_id: str, lap_number: int = None):
        if not self.current_session:
            raise ValueError("Session not loaded")
        
        laps = self.current_session.laps.pick_driver(driver_id)
        if lap_number:
            lap = laps[laps["LapNumber"] == lap_number].iloc[0]
        else:
            lap = laps.pick_fastest()
            
        tel = lap.get_car_data().add_distance()
        
        return {
            "Driver": driver_id,
            "LapNumber": int(lap["LapNumber"]),
            "Distance": tel["Distance"].tolist(),
            "Speed": tel["Speed"].tolist(),
            "Throttle": tel["Throttle"].tolist(),
            "Brake": tel["Brake"].tolist(),
            "RPM": tel["RPM"].tolist(),
            "Gear": tel["nGear"].tolist(),
            "LapTime": lap["LapTime"].total_seconds()
        }
        
    def get_position_changes(self):
        if not self.current_session:
             raise ValueError("Session not loaded")
        
        data = []
        drivers = self.current_session.drivers
        for drv_id in drivers:
             drv_laps = self.current_session.laps.pick_driver(drv_id)
             # Basic position tracking per lap
             for _, lap in drv_laps.iterrows():
                 data.append({
                     "Driver": lap["Driver"],
                     "LapNumber": lap["LapNumber"],
                     "Position": lap["Position"]
                 })
        return data
        
    def get_strategy_data(self):
         if not self.current_session:
             raise ValueError("Session not loaded")
             
         stints = []
         drivers = self.current_session.drivers
         for drv in drivers:
             driver_laps = self.current_session.laps.pick_driver(drv)
             grouped = driver_laps.groupby(["Stint", "Compound"])
             for (stint_id, compound), group in grouped:
                 stints.append({
                     "Driver": self.current_session.get_driver(drv)["Abbreviation"],
                     "Stint": int(stint_id),
                     "Compound": compound,
                     "StartLap": int(group["LapNumber"].min()),
                     "EndLap": int(group["LapNumber"].max()),
                     "Laps": int(len(group))
                 })
         return stints

# Singleton instance
service = FastF1Service()

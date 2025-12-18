import fastf1
import fastf1.plotting
import pandas as pd
import numpy as np
import os
from typing import List, Dict, Any, Optional
import matplotlib.pyplot as plt
import seaborn as sns
import io
import base64

# Enable Matplotlib patches for plotting timedelta values and load
# FastF1's dark color scheme
fastf1.plotting.setup_mpl(mpl_timedelta_support=True, color_scheme='fastf1')
from fastf1.core import Laps
from timple.timedelta import strftimedelta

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

    def get_qualifying_results(self):
        if not self.current_session:
            raise ValueError("Session not loaded")
        
        # Ensure we have results
        try:
            results = self.current_session.results
        except Exception:
            # Fallback if results are not available immediately
            return []

        data = []
        # sort by position just in case
        results = results.sort_values(by="Position")

        for _, row in results.iterrows():
            # Q1, Q2, Q3 times are usually columns 'Q1', 'Q2', 'Q3'
            # They are Timedelta objects, need formatting
            def fmt_time(t):
                if pd.isnull(t): return ""
                # fastf1 might have them as NaT
                return str(t).split()[2][:-3] if "days" in str(t) else str(t)

            # Safer access
            q1 = row.get("Q1", pd.NaT)
            q2 = row.get("Q2", pd.NaT)
            q3 = row.get("Q3", pd.NaT)

            data.append({
                "Position": row["Position"],
                "Driver": row["Abbreviation"],
                "Team": row["TeamName"],
                "Q1": fmt_time(q1) if not pd.isnull(q1) else "",
                "Q2": fmt_time(q2) if not pd.isnull(q2) else "",
                "Q3": fmt_time(q3) if not pd.isnull(q3) else ""
            })
        return data

    def get_laptimes_distribution(self):
        if not self.current_session:
             raise ValueError("Session not loaded")

        # Based on user provided sample code
        
        # 1. Get point finishers (top 10)
        # Check if we have results, otherwise just pick top 10 from driver list? 
        # Safest is to use drivers list but maybe sort by something?
        # Let's try to get top 10 from results if possible, else just first 10
        try:
            drivers = self.current_session.drivers[:10]
            # Try to sort by finish position if available
            if hasattr(self.current_session, 'results') and not self.current_session.results.empty:
                sorted_results = self.current_session.results.sort_values(by="Position")
                drivers = sorted_results["DriverNumber"].iloc[:10].tolist()
        except:
            drivers = self.current_session.drivers[:10]

        # 2. Get laps
        driver_laps = self.current_session.laps.pick_drivers(drivers).pick_quicklaps()
        driver_laps = driver_laps.reset_index()
        
        # 3. Finishing order for plot
        finishing_order = [self.current_session.get_driver(i)["Abbreviation"] for i in drivers]

        # 4. Prepare data for seaborn
        # Seaborn doesn't have proper timedelta support, so convert to float (seconds)
        driver_laps["LapTime(s)"] = driver_laps["LapTime"].dt.total_seconds()

        # 5. Create Plot
        fig, ax = plt.subplots(figsize=(10, 5))
        
        # Setup seaborn style within the plot context to avoid global side effects if possible
        # but we already set setup_mpl globally.

        sns.violinplot(data=driver_laps,
               x="Driver",
               y="LapTime(s)",
               hue="Driver",
               inner=None,
               density_norm="area",
               order=finishing_order,
               palette=fastf1.plotting.get_driver_color_mapping(session=self.current_session),
               ax=ax
               )

        sns.swarmplot(data=driver_laps,
              x="Driver",
              y="LapTime(s)",
              order=finishing_order,
              hue="Compound",
              palette=fastf1.plotting.get_compound_mapping(session=self.current_session),
              hue_order=["SOFT", "MEDIUM", "HARD"],
              linewidth=0,
              size=4,
              ax=ax
              )

        ax.set_xlabel("Driver")
        ax.set_ylabel("Lap Time (s)")
        # Make title dynamic
        event_name = self.current_session.event.EventName if hasattr(self.current_session.event, 'EventName') else "Session"
        plt.suptitle(f"{self.year} {event_name} Lap Time Distributions")
        sns.despine(left=True, bottom=True)
        
        plt.tight_layout()
        
        # 6. Save to buffer
        buf = io.BytesIO()
        plt.savefig(buf, format='png')
        buf.seek(0)
        plt.close(fig)
        
        # 7. Encode
        img_str = base64.b64encode(buf.read()).decode('utf-8')
        return img_str

    def get_track_map_with_corners(self):
        if not self.current_session:
             raise ValueError("Session not loaded")

        # Based on user provided sample code for Track Map with numbered corners

        try:
            lap = self.current_session.laps.pick_fastest()
            pos = lap.get_pos_data()
            circuit_info = self.current_session.get_circuit_info()
        except Exception as e:
            # If no laps or circuit info issues
            print(f"Error getting track data: {e}")
            return None

        # Helper function for rotation
        def rotate(xy, *, angle):
            rot_mat = np.array([[np.cos(angle), np.sin(angle)],
                                [-np.sin(angle), np.cos(angle)]])
            return np.matmul(xy, rot_mat)

        # Get track coordinates
        track = pos.loc[:, ('X', 'Y')].to_numpy()

        # Convert rotation angle
        track_angle = circuit_info.rotation / 180 * np.pi

        # Rotate track
        rotated_track = rotate(track, angle=track_angle)

        # Prepare Data Structure
        track_data = {
            "track_x": rotated_track[:, 0].tolist(),
            "track_y": rotated_track[:, 1].tolist(),
            "corners": [],
            "connectors": []
        }

        # Corner markers
        offset_vector = [500, 0] # Arbitrary offset

        # Iterate over corners
        if circuit_info is not None and circuit_info.corners is not None:
             for _, corner in circuit_info.corners.iterrows():
                txt = f"{corner['Number']}{corner['Letter']}"
                offset_angle = corner['Angle'] / 180 * np.pi

                # Rotate offset vector
                offset_x, offset_y = rotate(offset_vector, angle=offset_angle)

                # Add offset to position
                text_x = corner['X'] + offset_x
                text_y = corner['Y'] + offset_y

                # Rotate text position
                text_x, text_y = rotate([text_x, text_y], angle=track_angle)

                # Rotate center of corner
                track_x, track_y = rotate([corner['X'], corner['Y']], angle=track_angle)
                
                track_data["corners"].append({
                    "x": text_x,
                    "y": text_y,
                    "label": txt
                })
                
                track_data["connectors"].append({
                    "x": [track_x, text_x],
                    "y": [track_y, text_y]
                })

        return track_data

    def get_qualifying_gap_chart(self, driver_ids: List[str] = None):
        if not self.current_session:
             raise ValueError("Session not loaded")

        # Logic based on user snippet
        session = self.current_session
        try:
            drivers = pd.unique(session.laps['Driver'])
            
            # Filter drivers if requested
            if driver_ids:
                drivers = [d for d in drivers if d in driver_ids]

            list_fastest_laps = list()
            for drv in drivers:
                try:
                    drvs_fastest_lap = session.laps.pick_drivers(drv).pick_fastest()
                    # Check if empty (e.g. no time set)
                    if pd.notna(drvs_fastest_lap['LapTime']):
                        list_fastest_laps.append(drvs_fastest_lap)
                except Exception:
                    continue
            
            if not list_fastest_laps:
                 return None

            fastest_laps = Laps(list_fastest_laps) \
                .sort_values(by='LapTime') \
                .reset_index(drop=True)

            pole_lap = fastest_laps.pick_fastest()
            fastest_laps['LapTimeDelta'] = fastest_laps['LapTime'] - pole_lap['LapTime']

            team_colors = list()
            for index, lap in fastest_laps.iterlaps():
                color = fastf1.plotting.get_team_color(lap['Team'], session=session)
                team_colors.append(color)

            fig, ax = plt.subplots(figsize=(10, len(drivers) * 0.5 + 2)) # Dynamic height
            ax.barh(fastest_laps.index, fastest_laps['LapTimeDelta'],
                    color=team_colors, edgecolor='grey')
            ax.set_yticks(fastest_laps.index)
            ax.set_yticklabels(fastest_laps['Driver'])

            # show fastest at the top
            ax.invert_yaxis()

            # draw vertical lines behind the bars
            ax.set_axisbelow(True)
            ax.xaxis.grid(True, which='major', linestyle='--', color='gray', zorder=-1000) # changed color to gray for visibility on dark if needed

            lap_time_string = strftimedelta(pole_lap['LapTime'], '%m:%s.%ms')
            
            event_year = session.event.year if hasattr(session.event, 'year') else self.year
            event_name = session.event['EventName'] if 'EventName' in session.event else "Event"

            plt.suptitle(f"{event_name} {event_year} Qualifying\n"
                         f"Fastest Lap: {lap_time_string} ({pole_lap['Driver']})")
            
             # Style adjustments for dark theme (since app seems dark)
            ax.set_facecolor('none')
            fig.patch.set_facecolor('none')
            ax.tick_params(colors='white')
            ax.xaxis.label.set_color('white')
            ax.yaxis.label.set_color('white')
            for spine in ax.spines.values():
                spine.set_edgecolor('white')
            plt.suptitle(f"{event_name} {event_year} Qualifying\n"
                         f"Fastest Lap: {lap_time_string} ({pole_lap['Driver']})", color='white')

            plt.tight_layout()

            # Save to buffer
            buf = io.BytesIO()
            plt.savefig(buf, format='png', transparent=True)
            buf.seek(0)
            plt.close(fig)

            img_str = base64.b64encode(buf.read()).decode('utf-8')
            return img_str
            
        except Exception as e:
            print(f"Error generating qualifying gap chart: {e}")
            return None

# Singleton instance
service = FastF1Service()

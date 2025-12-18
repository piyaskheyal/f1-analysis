from fastapi import APIRouter, HTTPException, Query
from typing import List, Optional
from app.services.fastf1_service import service

router = APIRouter()

@router.get("/years")
def get_years():
    return {"years": service.get_years()}

@router.get("/events/{year}")
def get_events(year: int):
    try:
        return {"events": service.get_events(year)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/sessions/{year}/{event_id}")
def get_sessions(year: int, event_id: str):
    try:
        # Note: event_id might need to be cast to int if it's the round number, 
        # or keep as string if it's the country/location. 
        # FastF1 is flexible. Let's try to interpret it.
        # If it's a digit, treat as round number (int), else string.
        evt = int(event_id) if event_id.isdigit() else event_id
        return {"sessions": service.get_sessions(year, evt)}
    except Exception as e:
         raise HTTPException(status_code=500, detail=str(e))

@router.get("/session/load")
def load_session(year: int, event_id: str, session_type: str):
    try:
        evt = int(event_id) if event_id.isdigit() else event_id
        success = service.load_session(year, evt, session_type)
        if not success:
            raise HTTPException(status_code=404, detail="Session not found or could not be loaded")
        return {"message": "Session loaded successfully"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/drivers")
def get_drivers():
    try:
        return {"drivers": service.get_drivers()}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/analysis/circuit")
def get_circuit():
    try:
        return service.get_circuit_info()
    except ValueError:
        raise HTTPException(status_code=400, detail="Session not loaded")

@router.get("/analysis/lap_times")
def get_lap_times(driver_ids: Optional[List[str]] = Query(None)):
    try:
        return {"laps": service.get_lap_times(driver_ids)}
    except ValueError:
        raise HTTPException(status_code=400, detail="Session not loaded")

@router.get("/analysis/telemetry")
def get_telemetry(driver_id: str, lap_number: Optional[int] = None):
    try:
        return service.get_telemetry(driver_id, lap_number)
    except ValueError:
        raise HTTPException(status_code=400, detail="Session not loaded")
    except Exception as e:
        print(e)
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/analysis/positions")
def get_positions():
    try:
        return {"positions": service.get_position_changes()}
    except ValueError:
        raise HTTPException(status_code=400, detail="Session not loaded")

@router.get("/analysis/strategy")
def get_strategy():
    try:
        return {"stints": service.get_strategy_data()}
    except ValueError:
        raise HTTPException(status_code=400, detail="Session not loaded")

@router.get("/analysis/qualifying_results")
def get_qualifying_results():
    try:
        return {"results": service.get_qualifying_results()}
    except ValueError:
        raise HTTPException(status_code=400, detail="Session not loaded")

@router.get("/analysis/laptimes_distribution")
def get_laptimes_distribution():
    try:
        # Returns base64 string
        return {"image": service.get_laptimes_distribution()}
    except ValueError:
        raise HTTPException(status_code=400, detail="Session not loaded")
    except Exception as e:
        print(e)
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/analysis/track_map")
def get_track_map():
    try:
        return {"track_data": service.get_track_map_with_corners()}
    except ValueError:
        raise HTTPException(status_code=400, detail="Session not loaded")
    except Exception as e:
        print(e)
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/analysis/qualifying_gap_chart")
def get_qualifying_gap_chart(driver_ids: Optional[List[str]] = Query(None)):
    try:
        return {"image": service.get_qualifying_gap_chart(driver_ids)}
    except ValueError:
        raise HTTPException(status_code=400, detail="Session not loaded")
    except Exception as e:
        print(e)
        raise HTTPException(status_code=500, detail=str(e))

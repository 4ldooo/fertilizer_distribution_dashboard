import geopandas as gpd
import pandas as pd
from shapely.geometry import shape
from app.models import Region, Warehouse, Kiosk, Distribution

def load_frames():
    regions = []
    for r in Region.query.all():
        if r.geojson:
            regions.append({"region_code":r.code,"region_name":r.name,"geometry":shape(r.geojson)})
    rg = gpd.GeoDataFrame(regions, geometry="geometry", crs="EPSG:4326") if regions else gpd.GeoDataFrame(columns=["region_code","region_name","geometry"], geometry="geometry", crs="EPSG:4326")
    wh = pd.DataFrame([{"code":x.code,"name":x.name,"region_code":x.region_code,"latitude":x.latitude,"longitude":x.longitude,"stock_ton":x.stock_ton} for x in Warehouse.query.all()])
    ki = pd.DataFrame([{"code":x.code,"name":x.name,"region_code":x.region_code,"latitude":x.latitude,"longitude":x.longitude} for x in Kiosk.query.all()])
    di = pd.DataFrame([{"region_code":x.region_code,"period":x.period,"fertilizer_type":x.fertilizer_type,"allocation_ton":x.allocation_ton,"demand_ton":x.demand_ton,"distributed_ton":x.distributed_ton} for x in Distribution.query.all()])
    return rg, wh, ki, di

def region_stats(rg, di, period=None):
    selected = di if not period or di.empty else di[di.period == period]
    if selected.empty:
        st = pd.DataFrame(columns=["region_code","allocation_ton","demand_ton","distributed_ton","fulfillment_rate"])
    else:
        st = selected.groupby("region_code",as_index=False)[["allocation_ton","demand_ton","distributed_ton"]].sum()
        st["fulfillment_rate"] = st.distributed_ton / st.demand_ton.where(st.demand_ton > 0) * 100
    if not rg.empty:
        rg = rg.merge(st,on="region_code",how="left")
        for c in ["allocation_ton","demand_ton","distributed_ton"]:
            rg[c] = rg[c].fillna(0)
    return rg, st

def buffer_analysis(wh, radius_m=3000):
    if wh.empty:
        return None
    points = gpd.GeoDataFrame(wh.copy(),geometry=gpd.points_from_xy(wh.longitude,wh.latitude),crs="EPSG:4326")
    metric = points.estimate_utm_crs()
    if metric is None:
        return None
    projected = points.to_crs(metric)
    projected["geometry"] = projected.geometry.buffer(radius_m)
    merged = projected.geometry.union_all()
    out = gpd.GeoDataFrame({"name":["buffer_gudang"]},geometry=[merged],crs=metric)
    return out.to_crs(4326)


def spatial_join_summary(regions, warehouses, kiosks):
    """Validasi spasial titik fasilitas terhadap polygon wilayah."""
    if regions.empty:
        return {"warehouse_matched": 0, "warehouse_total": len(warehouses),
                "kiosk_matched": 0, "kiosk_total": len(kiosks)}
    result = {}
    for label, frame in [("warehouse", warehouses), ("kiosk", kiosks)]:
        if frame.empty:
            result[label + "_matched"] = 0
            result[label + "_total"] = 0
            continue
        points = gpd.GeoDataFrame(
            frame.copy(),
            geometry=gpd.points_from_xy(frame.longitude, frame.latitude),
            crs="EPSG:4326"
        )
        joined = gpd.sjoin(
            points, regions[["region_code", "geometry"]],
            how="left", predicate="within"
        )
        result[label + "_matched"] = int(joined["index_right"].notna().sum())
        result[label + "_total"] = len(points)
    return result

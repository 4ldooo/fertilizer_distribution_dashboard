
import json
import pandas as pd
import geopandas as gpd

from shapely.geometry import Polygon, mapping
from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash
)

from app import db
from app.models import Region, Warehouse, Kiosk, Distribution
from app.analytics import (
    load_frames,
    region_stats,
    buffer_analysis,
    spatial_join_summary
)
from app.charts import build_charts


main = Blueprint("main", __name__)


# =====================================================
# DASHBOARD
# =====================================================

@main.route("/")
def dashboard():
    # Mengambil seluruh data geospasial
    rg, wh, ki, di = load_frames()

    # Mengambil daftar periode distribusi
    periods = (
        sorted(di.period.dropna().unique().tolist())
        if not di.empty else []
    )

    period = request.args.get("period")

    if period is None and periods:
        period = periods[-1]

    # Menghitung statistik wilayah
    rg2, st = region_stats(rg, di, period)

    # Filter distribusi berdasarkan periode
    if period and not di.empty:
        selected = di[di.period == period]
    else:
        selected = di

    # Peringkat wilayah (terendah dulu) dan perbandingan periode sebelumnya
    names = dict(zip(rg.region_code, rg.region_name)) if not rg.empty else {}
    ranking = [
        {"name": names.get(r.region_code, r.region_code),
         "demand": r.demand_ton, "sent": r.distributed_ton,
         "gap": max(r.demand_ton - r.distributed_ton, 0),
         "rate": r.distributed_ton / r.demand_ton * 100}
        for r in st.itertuples() if r.demand_ton > 0
    ]
    ranking.sort(key=lambda x: x["rate"])

    delta = None
    if period in periods and periods.index(period) > 0:
        prev = di[di.period == periods[periods.index(period) - 1]]
        cur = di[di.period == period]
        if prev.demand_ton.sum() > 0 and cur.demand_ton.sum() > 0:
            delta = float(cur.distributed_ton.sum() / cur.demand_ton.sum()
                          - prev.distributed_ton.sum() / prev.demand_ton.sum()) * 100

    # Menghitung total stok gudang
    stock = sum(
        warehouse.stock_ton
        for warehouse in Warehouse.query.all()
    )

    # Menghitung total distribusi dan kebutuhan
    distributed = (
        float(selected.distributed_ton.sum())
        if not selected.empty else 0
    )

    demand = (
        float(selected.demand_ton.sum())
        if not selected.empty else 0
    )

    # Menghitung persentase pemenuhan kebutuhan
    ratio = (
        distributed / demand * 100
        if demand > 0 else 0
    )

    # Analisis buffer gudang dengan radius 3 km
    buffers = buffer_analysis(wh, radius_m=3000)

    # Analisis spatial join
    join_info = spatial_join_summary(rg, wh, ki)

    # Membuat visualisasi Plotly
    charts = build_charts(
        rg2,
        wh,
        ki,
        di,
        st,
        buffers,
        period
    )

    return render_template(
        "dashboard.html",
        charts=charts,
        ranking=ranking,
        delta=delta,
        demand=demand,
        periods=periods,
        selected_period=period,
        total_stock=stock,
        total_distributed=distributed,
        fulfillment=ratio,
        warehouse_count=len(wh),
        kiosk_count=len(ki),
        region_count=len(rg),
        join_info=join_info
    )


# =====================================================
# HALAMAN DATA
# =====================================================

@main.route("/data")
def data_page():

    warehouses = Warehouse.query.all()
    kiosks = Kiosk.query.all()
    regions = Region.query.all()

    distributions = (
        Distribution.query
        .order_by(Distribution.period.desc())
        .limit(100)
        .all()
    )

    return render_template(
        "data.html",
        warehouses=warehouses,
        kiosks=kiosks,
        regions=regions,
        distributions=distributions
    )


# =====================================================
# UPLOAD DATA
# =====================================================

@main.route("/upload", methods=["GET", "POST"])
def upload():

    if request.method == "POST":

        kind = request.form.get("kind")
        file = request.files.get("file")

        try:

            # Validasi file
            if not file or not file.filename:
                raise ValueError("Pilih file terlebih dahulu.")

            # -------------------------------------------------
            # IMPORT DATA WILAYAH (GEOJSON)
            # -------------------------------------------------

            if kind == "regions":

                gdf = gpd.read_file(file)

                if gdf.empty:
                    raise ValueError("File GeoJSON tidak memiliki data.")

                if gdf.crs is None:
                    raise ValueError("CRS GeoJSON tidak diketahui.")

                gdf = gdf.to_crs("EPSG:4326")

                required_columns = {
                    "region_code",
                    "region_name"
                }

                if not required_columns.issubset(gdf.columns):
                    raise ValueError(
                        "Kolom wajib: region_code dan region_name."
                    )

                for _, row in gdf.iterrows():

                    if row.geometry is None or row.geometry.is_empty:
                        continue

                    geometry_json = json.loads(
                        gpd.GeoSeries(
                            [row.geometry],
                            crs="EPSG:4326"
                        ).to_json()
                    )["features"][0]["geometry"]

                    code = str(row.region_code)
                    name = str(row.region_name)

                    obj = Region.query.filter_by(
                        code=code
                    ).first()

                    if obj is None:
                        obj = Region(code=code)
                        db.session.add(obj)

                    obj.name = name
                    obj.geojson = geometry_json

                db.session.commit()

                flash(
                    f"{len(gdf)} fitur wilayah berhasil diimpor.",
                    "success"
                )

            # -------------------------------------------------
            # IMPORT DATA CSV
            # -------------------------------------------------

            elif kind in [
                "warehouses",
                "kiosks",
                "distributions"
            ]:

                df = pd.read_csv(file)

                if df.empty:
                    raise ValueError("File CSV tidak memiliki data.")

                schemas = {
                    "warehouses": {
                        "code",
                        "name",
                        "region_code",
                        "latitude",
                        "longitude",
                        "stock_ton"
                    },

                    "kiosks": {
                        "code",
                        "name",
                        "region_code",
                        "latitude",
                        "longitude"
                    },

                    "distributions": {
                        "region_code",
                        "period",
                        "fertilizer_type",
                        "allocation_ton",
                        "demand_ton",
                        "distributed_ton"
                    }
                }

                required_columns = schemas[kind]

                if not required_columns.issubset(df.columns):
                    missing = required_columns - set(df.columns)

                    raise ValueError(
                        "Kolom CSV belum lengkap: "
                        + ", ".join(sorted(missing))
                    )

                # ---------------------------------------------
                # DATA GUDANG
                # ---------------------------------------------

                if kind == "warehouses":

                    for _, row in df.iterrows():

                        obj = Warehouse.query.filter_by(
                            code=str(row["code"])
                        ).first()

                        if obj is None:
                            obj = Warehouse(
                                code=str(row["code"])
                            )
                            db.session.add(obj)

                        obj.name = str(row["name"])
                        obj.region_code = str(row["region_code"])
                        obj.latitude = float(row["latitude"])
                        obj.longitude = float(row["longitude"])
                        obj.stock_ton = float(row["stock_ton"])

                # ---------------------------------------------
                # DATA KIOS
                # ---------------------------------------------

                elif kind == "kiosks":

                    for _, row in df.iterrows():

                        obj = Kiosk.query.filter_by(
                            code=str(row["code"])
                        ).first()

                        if obj is None:
                            obj = Kiosk(
                                code=str(row["code"])
                            )
                            db.session.add(obj)

                        obj.name = str(row["name"])
                        obj.region_code = str(row["region_code"])
                        obj.latitude = float(row["latitude"])
                        obj.longitude = float(row["longitude"])

                # ---------------------------------------------
                # DATA DISTRIBUSI
                # ---------------------------------------------

                elif kind == "distributions":

                    for _, row in df.iterrows():

                        distribution = Distribution(
                            region_code=str(row["region_code"]),
                            period=str(row["period"]),
                            fertilizer_type=str(row["fertilizer_type"]),
                            allocation_ton=float(row["allocation_ton"]),
                            demand_ton=float(row["demand_ton"]),
                            distributed_ton=float(row["distributed_ton"])
                        )

                        db.session.add(distribution)

                db.session.commit()

                flash(
                    f"{len(df)} baris data berhasil diimpor.",
                    "success"
                )

            else:
                raise ValueError("Jenis data tidak valid.")

        except Exception as e:

            db.session.rollback()

            flash(
                f"Gagal mengimpor data: {str(e)}",
                "danger"
            )

        return redirect(url_for("main.upload"))

    return render_template("upload.html")


# =====================================================
# MEMBUAT DATA DEMO
# =====================================================

@main.route("/seed-demo", methods=["POST"])
def seed_demo():

    # Mencegah data demo dibuat berulang
    if (
        Region.query.first()
        or Warehouse.query.first()
        or Distribution.query.first()
    ):

        flash(
            "Database sudah berisi data. "
            "Reset dahulu jika ingin mengganti dengan data demo.",
            "warning"
        )

        return redirect(url_for("main.dashboard"))

    try:

        # ---------------------------------------------
        # DATA WILAYAH
        # ---------------------------------------------

        zones = [
            ("DEMO-01", "Zona Demo Barat", 108.48, -6.73),
            ("DEMO-02", "Zona Demo Tengah", 108.545, -6.73),
            ("DEMO-03", "Zona Demo Timur", 108.61, -6.80),
            ("DEMO-04", "Zona Demo Selatan", 108.55, -6.80)
        ]

        for code, name, lon, lat in zones:

            poly = Polygon([
                (lon - 0.025, lat - 0.025),
                (lon + 0.025, lat - 0.025),
                (lon + 0.025, lat + 0.025),
                (lon - 0.025, lat + 0.025),
                (lon - 0.025, lat - 0.025)
            ])

            db.session.add(
                Region(
                    code=code,
                    name=name,
                    geojson=mapping(poly)
                )
            )

        # ---------------------------------------------
        # DATA GUDANG
        # ---------------------------------------------

        warehouses = [
            ("G-001", "Gudang Demo 1", "DEMO-01", -6.72, 108.49, 420),
            ("G-002", "Gudang Demo 2", "DEMO-04", -6.79, 108.56, 350)
        ]

        for code, name, region, lat, lon, stock in warehouses:

            db.session.add(
                Warehouse(
                    code=code,
                    name=name,
                    region_code=region,
                    latitude=lat,
                    longitude=lon,
                    stock_ton=stock
                )
            )

        # ---------------------------------------------
        # DATA KIOS
        # ---------------------------------------------

        kiosks = [
            ("K-001", "Kios Demo 1", "DEMO-01", -6.71, 108.50),
            ("K-002", "Kios Demo 2", "DEMO-02", -6.72, 108.545),
            ("K-003", "Kios Demo 3", "DEMO-03", -6.80, 108.61),
            ("K-004", "Kios Demo 4", "DEMO-04", -6.80, 108.55)
        ]

        for code, name, region, lat, lon in kiosks:

            db.session.add(
                Kiosk(
                    code=code,
                    name=name,
                    region_code=region,
                    latitude=lat,
                    longitude=lon
                )
            )

        # ---------------------------------------------
        # DATA DISTRIBUSI
        # ---------------------------------------------

        periods = [
            ("2026-01", 0.72),
            ("2026-02", 0.83),
            ("2026-03", 0.78),
            ("2026-04", 0.91)
        ]

        for period, factor in periods:

            for i, (code, name, lon, lat) in enumerate(zones):

                demand = [500, 650, 420, 580][i]

                distributed = (
                    demand
                    * factor
                    * [1, 0.9, 1.08, 0.95][i]
                )

                db.session.add(
                    Distribution(
                        region_code=code,
                        period=period,
                        fertilizer_type="Urea",
                        allocation_ton=demand * 0.95,
                        demand_ton=demand,
                        distributed_ton=distributed
                    )
                )

        db.session.commit()

        flash(
            "Data demo berhasil dibuat. "
            "Seluruh lokasi dan angka bersifat sintetis, bukan data resmi.",
            "success"
        )

    except Exception as e:

        db.session.rollback()

        flash(
            f"Gagal membuat data demo: {str(e)}",
            "danger"
        )

    return redirect(url_for("main.dashboard"))


# =====================================================
# RESET DATABASE
# =====================================================

@main.route("/reset-demo", methods=["POST"])
def reset_demo():

    try:

        Distribution.query.delete()
        Kiosk.query.delete()
        Warehouse.query.delete()
        Region.query.delete()

        db.session.commit()

        flash(
            "Semua data aplikasi berhasil dihapus.",
            "warning"
        )

    except Exception as e:

        db.session.rollback()

        flash(
            f"Gagal menghapus data: {str(e)}",
            "danger"
        )

    return redirect(url_for("main.dashboard"))

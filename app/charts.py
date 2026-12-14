
import json
import math
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go


def fit_view(warehouses, kiosks):
    frames = [f[["latitude", "longitude"]] for f in (warehouses, kiosks) if not f.empty]
    if not frames:
        return None
    p = pd.concat(frames)
    lat, lon = p.latitude, p.longitude
    span = max(lat.max() - lat.min(), lon.max() - lon.min(), 0.05)
    return dict(
        center=dict(lat=(lat.max() + lat.min()) / 2, lon=(lon.max() + lon.min()) / 2),
        zoom=max(3, min(13, math.log2(360 / span) - 1.4))
    )


def render_chart(fig, height=350, view=None):
    fig.update_layout(
        height=height,
        autosize=True,
        margin=dict(l=15, r=15, t=15, b=15),
        paper_bgcolor="white",
        plot_bgcolor="white",
        font=dict(
            family="Arial",
            size=11,
            color="#344054"
        ),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="left",
            x=0
        )
    )

    is_map = any(t.type.endswith("map") for t in fig.data)
    if is_map:
        if view:
            fig.update_layout(map=view)
        fig.update_layout(
            margin=dict(l=0, r=0, t=0, b=0),
            legend=dict(orientation="h", x=0.01, y=0.99, yanchor="top",
                        bgcolor="rgba(255,255,255,0.92)", title_text="")
        )
        fig.update_traces(marker_line_width=2, marker_line_color="#ffffff",
                          selector=dict(type="choroplethmap"))

    return fig.to_html(
        full_html=False,
        include_plotlyjs=False,
        config={
            "responsive": True,
            "displayModeBar": False,
            "scrollZoom": is_map
        }
    )


def build_charts(
    regions,
    warehouses,
    kiosks,
    distributions,
    stats,
    buffer_gdf=None,
    period=None
):
    names = dict(zip(regions.region_code, regions.region_name)) if not regions.empty else {}
    flows = distributions
    if period and not distributions.empty:
        flows = distributions[distributions.period == period]

    result = {}
    view = fit_view(warehouses, kiosks)

    center = {
        "lat": -6.75,
        "lon": 108.55
    }

    # =========================================
    # 1. PETA LOKASI GUDANG DAN KIOS
    # =========================================

    points = []

    if not warehouses.empty:
        wh = warehouses[
            ["name", "latitude", "longitude"]
        ].copy()

        wh["jenis"] = "Gudang"
        points.append(wh)

    if not kiosks.empty:
        ki = kiosks[
            ["name", "latitude", "longitude"]
        ].copy()

        ki["jenis"] = "Kios"
        points.append(ki)

    if points:
        point_data = pd.concat(
            points,
            ignore_index=True
        )

        fig = px.scatter_map(
            point_data,
            lat="latitude",
            lon="longitude",
            color="jenis",
            hover_name="name",
            zoom=11,
            center=center,
            map_style="carto-voyager",
            color_discrete_sequence=[
                "#1f9d6b",
                "#e8a33d"
            ]
        )

        fig.update_traces(marker=dict(size=14, color="#d9730d"))
        fig.update_traces(marker=dict(size=22, color="#0b5d40"), selector=dict(name="Gudang"))

    else:
        fig = go.Figure()
        fig.add_annotation(
            text="Belum ada data lokasi",
            showarrow=False
        )

    result["locations"] = render_chart(
        fig,
        height=420,
        view=view
    )

    # =========================================
    # 2. PETA CHOROPLETH WILAYAH
    # =========================================

    if (
        not regions.empty
        and "fulfillment_rate" in regions.columns
    ):

        geojson = json.loads(
            regions.to_json()
        )

        fig = px.choropleth_map(
            regions,
            geojson=geojson,
            locations="region_code",
            featureidkey="properties.region_code",
            color="fulfillment_rate",
            hover_name="region_name",
            hover_data=[
                "demand_ton",
                "distributed_ton"
            ],
            color_continuous_scale=["#d64545", "#e8a33d", "#1f9d6b"],
            range_color=[50, 100],
            labels={"fulfillment_rate": "Pemenuhan (%)", "demand_ton": "Kebutuhan (ton)", "distributed_ton": "Penyaluran (ton)"},
            map_style="carto-voyager",
            center=center,
            zoom=11,
            opacity=0.65
        )

    else:
        fig = go.Figure()
        fig.add_annotation(
            text="Belum ada data wilayah",
            showarrow=False
        )

    result["choropleth"] = render_chart(
        fig,
        height=440,
        view=view
    )

    # =========================================
    # 3. BUFFER JANGKAUAN GUDANG
    # =========================================

    if (
        buffer_gdf is not None
        and not buffer_gdf.empty
    ):

        buffer_data = buffer_gdf.copy()
        buffer_data["buffer_id"] = "jangkauan"

        geojson_buffer = json.loads(
            buffer_data.to_json()
        )

        fig = px.choropleth_map(
            buffer_data,
            geojson=geojson_buffer,
            locations="buffer_id",
            featureidkey="properties.buffer_id",
            color_discrete_sequence=["#1f9d6b"],
            map_style="carto-voyager",
            center=center,
            zoom=11,
            opacity=0.35
        )

        # Tambahkan titik gudang
        if not warehouses.empty:
            fig.add_trace(
                go.Scattermap(
                    lat=warehouses["latitude"],
                    lon=warehouses["longitude"],
                    mode="markers",
                    marker=dict(
                        size=18,
                        color="#c0392b"
                    ),
                    text=warehouses["name"],
                    name="Gudang"
                )
            )

    else:
        fig = go.Figure()
        fig.add_annotation(
            text="Buffer gudang belum tersedia",
            showarrow=False
        )

    result["buffer"] = render_chart(
        fig,
        height=420,
        view=view
    )

    # =========================================
    # 4. SANKEY DISTRIBUSI
    # =========================================

    if not flows.empty:

        flow = flows.groupby(
            ["region_code", "fertilizer_type"],
            as_index=False
        )["distributed_ton"].sum()

        labels = list(
            dict.fromkeys(
                flow["region_code"].tolist()
                + flow["fertilizer_type"].tolist()
            )
        )

        indexes = {
            value: index
            for index, value in enumerate(labels)
        }

        fig = go.Figure(
            go.Sankey(
                node=dict(
                    label=[names.get(x, x) for x in labels],
                    color="#1f9d6b",
                    pad=18,
                    thickness=18
                ),
                link=dict(
                    color="rgba(31,157,107,0.28)",
                    source=[
                        indexes[x]
                        for x in flow["region_code"]
                    ],
                    target=[
                        indexes[x]
                        for x in flow["fertilizer_type"]
                    ],
                    value=flow[
                        "distributed_ton"
                    ].clip(lower=0).tolist()
                )
            )
        )

    else:
        fig = go.Figure()
        fig.add_annotation(
            text="Belum ada data distribusi",
            showarrow=False
        )

    result["sankey"] = render_chart(
        fig,
        height=350
    )

    # =========================================
    # 5. PERBANDINGAN DISTRIBUSI
    # =========================================

    if not stats.empty:

        fig = go.Figure()

        for column, label in [
            ("demand_ton", "Kebutuhan"),
            ("allocation_ton", "Alokasi"),
            ("distributed_ton", "Penyaluran")
        ]:

            fig.add_bar(
                x=[names.get(c, c) for c in stats["region_code"]],
                marker_color={"demand_ton": "#94a3a0", "allocation_ton": "#e8a33d", "distributed_ton": "#1f9d6b"}[column],
                y=stats[column],
                name=label
            )

        fig.update_layout(
            barmode="group",
            yaxis_title="Ton"
        )

    else:
        fig = go.Figure()
        fig.add_annotation(
            text="Belum ada data perbandingan",
            showarrow=False
        )

    result["bar"] = render_chart(
        fig,
        height=350
    )

    # =========================================
    # 6. TREN DISTRIBUSI BULANAN
    # =========================================

    if not distributions.empty:

        trend = distributions.groupby(
            "period",
            as_index=False
        )[[
            "demand_ton",
            "distributed_ton"
        ]].sum().sort_values("period")

        fig = go.Figure()

        fig.add_scatter(
            x=trend["period"],
            y=trend["demand_ton"],
            mode="lines+markers",
            name="Kebutuhan",
            line=dict(color="#e8a33d", width=3, dash="dot")
        )

        fig.add_scatter(
            x=trend["period"],
            y=trend["distributed_ton"],
            mode="lines+markers",
            name="Penyaluran",
            line=dict(color="#1f9d6b", width=4),
            fill="tozeroy",
            fillcolor="rgba(31,157,107,0.12)"
        )

        fig.update_layout(
            yaxis_title="Ton",
            xaxis_type="category",
            hovermode="x unified"
        )

    else:
        fig = go.Figure()
        fig.add_annotation(
            text="Belum ada data tren",
            showarrow=False
        )

    result["trend"] = render_chart(
        fig,
        height=350
    )

    return result

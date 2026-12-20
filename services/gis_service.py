from services.monitoring_service import get_kecamatan_rows

# Titik koordinat pusat wilayah 25 Kecamatan di Kabupaten Banyuwangi (Kode BPS 3510)
BANYUWANGI_KECAMATAN_COORDINATES = {
    "010": {"name": "Pesanggaran", "lat": -8.5703, "lng": 114.0997},
    "011": {"name": "Siliragung", "lat": -8.5562, "lng": 114.1180},
    "020": {"name": "Bangorejo", "lat": -8.5194, "lng": 114.1758},
    "030": {"name": "Purwoharjo", "lat": -8.5025, "lng": 114.2214},
    "040": {"name": "Tegaldlimo", "lat": -8.5133, "lng": 114.2823},
    "050": {"name": "Muncar", "lat": -8.4395, "lng": 114.3240},
    "060": {"name": "Cluring", "lat": -8.4315, "lng": 114.2162},
    "070": {"name": "Gambiran", "lat": -8.4136, "lng": 114.1520},
    "071": {"name": "Tegalsari", "lat": -8.4365, "lng": 114.1045},
    "080": {"name": "Glenmore", "lat": -8.3292, "lng": 114.0410},
    "090": {"name": "Kalibaru", "lat": -8.2850, "lng": 113.9806},
    "100": {"name": "Genteng", "lat": -8.3625, "lng": 114.1485},
    "110": {"name": "Srono", "lat": -8.3917, "lng": 114.2500},
    "120": {"name": "Rogojampi", "lat": -8.3097, "lng": 114.2922},
    "121": {"name": "Blimbingsari", "lat": -8.3106, "lng": 114.3400},
    "130": {"name": "Kabat", "lat": -8.2680, "lng": 114.3315},
    "140": {"name": "Singojuruh", "lat": -8.3139, "lng": 114.2278},
    "150": {"name": "Sempu", "lat": -8.3155, "lng": 114.1325},
    "160": {"name": "Songgon", "lat": -8.2250, "lng": 114.1780},
    "170": {"name": "Glagah", "lat": -8.2180, "lng": 114.3110},
    "171": {"name": "Licin", "lat": -8.1920, "lng": 114.2550},
    "180": {"name": "Banyuwangi", "lat": -8.2186, "lng": 114.3669},
    "190": {"name": "Giri", "lat": -8.1935, "lng": 114.3500},
    "200": {"name": "Kalipuro", "lat": -8.1380, "lng": 114.3580},
    "210": {"name": "Wongsorejo", "lat": -7.9550, "lng": 114.3850},
}


def _normalize_kec_name(name: str) -> str:
    return " ".join((name or "").strip().lower().split())


def _get_status_color(progress: float):
    if progress >= 80.0:
        return "#25835b"  # Hijau (Selesai/Hampir Selesai)
    if progress >= 50.0:
        return "#dba63a"  # Emas/Kuning (On Track)
    return "#bf3f32"  # Merah (Perlu Perhatian Khusus)


def get_gis_monitoring_data():
    """
    Menggabungkan data monitoring kecamatan dari database dengan koordinat geospasial
    untuk dirender di Peta Interaktif Leaflet.js.
    """
    kec_rows = get_kecamatan_rows()

    gis_features = []
    total_target = 0
    total_processed = 0
    high_count = 0
    medium_count = 0
    low_count = 0

    # Petakan hasil baris monitoring kecamatan berdasarkan nama resmi BPS dan fallback kode
    code_by_name = {
        _normalize_kec_name(coords["name"]): code
        for code, coords in BANYUWANGI_KECAMATAN_COORDINATES.items()
    }
    matched_db: dict[str, dict] = {}
    unmatched_rows = []
    for row in kec_rows:
        norm_name = _normalize_kec_name(row.get("kec_name", ""))
        canonical_code = code_by_name.get(norm_name)
        if canonical_code and canonical_code not in matched_db:
            matched_db[canonical_code] = row
        else:
            unmatched_rows.append(row)

    for row in unmatched_rows:
        raw_code = str(row.get("kec_code", "")).strip()
        if raw_code in BANYUWANGI_KECAMATAN_COORDINATES and raw_code not in matched_db:
            matched_db[raw_code] = row

    for code, coords in BANYUWANGI_KECAMATAN_COORDINATES.items():
        db_data = matched_db.get(code)
        if db_data:
            target = db_data.get("total_target", 0)
            processed = db_data.get("processed_count", 0)
            remaining = db_data.get("remaining_count", 0)
            open_c = db_data.get("open_count", 0)
            draft_c = db_data.get("draft_count", 0)
            sls_c = db_data.get("jumlah_sls", 0)
            pml_c = db_data.get("jumlah_pml", 0)
            pcl_c = db_data.get("jumlah_pcl", 0)
            progress = float(db_data.get("progress", 0.0))
            actual_code = db_data.get("kec_code") or code
            name = coords["name"] if _normalize_kec_name(db_data.get("kec_name", "")) == _normalize_kec_name(coords["name"]) else db_data.get("kec_name", coords["name"])
        else:
            target = 0
            processed = 0
            remaining = 0
            open_c = 0
            draft_c = 0
            sls_c = 0
            pml_c = 0
            pcl_c = 0
            progress = 0.0
            actual_code = code
            name = coords["name"]

        total_target += target
        total_processed += processed

        if progress >= 80.0:
            high_count += 1
            status_label = "Optimal (≥80%)"
        elif progress >= 50.0:
            medium_count += 1
            status_label = "Moderat (50-79%)"
        else:
            low_count += 1
            status_label = "Perlu Percepatan (<50%)"

        gis_features.append({
            "kec_code": actual_code,
            "kec_name": name,
            "lat": coords["lat"],
            "lng": coords["lng"],
            "jumlah_sls": sls_c,
            "jumlah_pml": pml_c,
            "jumlah_pcl": pcl_c,
            "total_target": target,
            "processed_count": processed,
            "remaining_count": remaining,
            "open_count": open_c,
            "draft_count": draft_c,
            "progress": progress,
            "status_label": status_label,
            "color": _get_status_color(progress),
        })

    # Urutkan berdasarkan progress untuk leaderboard spasial
    sorted_features = sorted(gis_features, key=lambda x: x["progress"], reverse=True)
    overall_progress = round((total_processed / total_target * 100), 2) if total_target > 0 else 0.0

    return {
        "features": gis_features,
        "leaderboard_top": sorted_features[:5],
        "leaderboard_bottom": sorted_features[-5:][::-1],
        "summary": {
            "total_kecamatan": len(BANYUWANGI_KECAMATAN_COORDINATES),
            "total_target": total_target,
            "total_processed": total_processed,
            "overall_progress": overall_progress,
            "high_progress_count": high_count,
            "medium_progress_count": medium_count,
            "low_progress_count": low_count,
            "center": [-8.2850, 114.2100],
            "zoom": 10,
        },
    }

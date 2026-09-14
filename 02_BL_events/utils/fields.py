# utils/fields.py
"""Feldlisten für die Paketextraktion.

Je Eintrag: (Spaltenname in der CSV, tshark-Feldname).
Der linke Name landet in der Kopfzeile, der rechte geht als -e an tshark.

Nur Paketfelder. Datei-Eigenschaften (Linktype, Snaplen, Hash) stehen in
capture_meta.csv und werden über capinfos ermittelt.
"""

ETH0_FIELDS = [
    ("frame_number", "frame.number"),
    ("frame_time_epoch", "frame.time_epoch"),
    ("frame_len", "frame.len"),
    ("frame_cap_len", "frame.cap_len"),
    ("eth_src", "eth.src"),
    ("eth_dst", "eth.dst"),
    ("eth_type", "eth.type"),
    ("ip_src", "ip.src"),
    ("ip_dst", "ip.dst"),
    ("ip_proto", "ip.proto"),
    ("ip_len", "ip.len"),
    ("tcp_srcport", "tcp.srcport"),
    ("tcp_dstport", "tcp.dstport"),
    ("tcp_stream", "tcp.stream"),
    ("tcp_flags", "tcp.flags"),
    ("tcp_len", "tcp.len"),
    ("tcp_seq", "tcp.seq"),
    ("tcp_analysis_retransmission", "tcp.analysis.retransmission"),
    ("tls_record_content_type", "tls.record.content_type"),
    ("tls_record_opaque_type", "tls.record.opaque_type"),
    ("tls_record_length", "tls.record.length"),
    ("udp_srcport", "udp.srcport"),
    ("udp_dstport", "udp.dstport"),
    ("dns_qry_name", "dns.qry.name"),
]

ZIGBEE_FIELDS = [
    ("frame_number", "frame.number"),
    ("frame_time_epoch", "frame.time_epoch"),
    ("frame_len", "frame.len"),
    ("wpan_frame_length", "wpan.frame_length"),
    ("wpan_frame_type", "wpan.frame_type"),
    # von claude ergaenzt: MAC-Kommando-ID. Ohne sie sind alle MAC-Kommandos
    # (Data Request, Association Request, Beacon Request) als wpan_frame_type
    # 0x0003 ununterscheidbar. Noetig, um in Kapitel 6 zu belegen, dass es sich
    # um Data Requests (Polling) handelt.
    ("wpan_cmd", "wpan.cmd"),
    ("wpan_security", "wpan.security"),
    ("wpan_ack_request", "wpan.ack_request"),
    ("wpan_pending", "wpan.pending"),
    ("wpan_pan_id_compression", "wpan.pan_id_compression"),
    ("wpan_version", "wpan.version"),
    ("wpan_src_addr_mode", "wpan.src_addr_mode"),
    ("wpan_dst_addr_mode", "wpan.dst_addr_mode"),
    ("wpan_seq_no", "wpan.seq_no"),
    ("wpan_dst_pan", "wpan.dst_pan"),
    ("wpan_src16", "wpan.src16"),
    ("wpan_dst16", "wpan.dst16"),
    ("wpan_src64", "wpan.src64"),
    ("wpan_dst64", "wpan.dst64"),
    ("zbee_nwk_frame_type", "zbee_nwk.frame_type"),
    # von claude ergaenzt: gleiche Begruendung eine Ebene hoeher. Die
    # NWK-Kommandoframes (Link Status, Route Request, ...) sind sonst nur als
    # Typ 0x0001 sichtbar. Wenn du das nicht willst, diese Zeile entfernen --
    # aber dann vor der Neuextraktion, nicht danach.
    ("zbee_nwk_cmd_id", "zbee_nwk.cmd.id"),
    ("zbee_nwk_radius", "zbee_nwk.radius"),
    ("zbee_nwk_seqno", "zbee_nwk.seqno"),
    ("zbee_nwk_src", "zbee_nwk.src"),
    ("zbee_nwk_dst", "zbee_nwk.dst"),
    ("zbee_sec_counter", "zbee.sec.counter"),
    ("zbee_sec_src64", "zbee.sec.src64"),
    ("zbee_sec_key_id", "zbee.sec.key_id"),
]
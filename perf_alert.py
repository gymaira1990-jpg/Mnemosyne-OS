#!/usr/bin/env python3
"""
Mnemosyne 性能水位告警 (perf_alert.py)
每30分钟检查: 内存/磁盘/连接数/慢查询; 超阈值写告警日志
阈值: 内存>85% / 磁盘>85% / PG连接>80 / 慢查询>2s
用法: venv/bin/python perf_alert.py
"""
import os, sys, subprocess, json, time
from datetime import datetime

ALERT_LOG = "/tmp/perf_alert.log"
THRESHOLDS = {"mem_pct": 85, "disk_pct": 85, "pg_conns": 80, "slow_ms": 2000, "cpu_pct": 90}


def sh(cmd):
    try:
        return subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=15).stdout.strip()
    except Exception:
        return ""


def main():
    alerts = []
    # 内存
    try:
        with open("/proc/meminfo", encoding="utf-8", errors="ignore") as f:
            d = {}
            for line in f:
                k, v = line.split(":")
                d[k.strip()] = int(v.strip().split()[0])
        total = d["MemTotal"]
        avail = d["MemAvailable"]
        mem_pct = (total - avail) / total * 100
        if mem_pct > THRESHOLDS["mem_pct"]:
            alerts.append(f"[MEM] {mem_pct:.0f}% used")
    except Exception:
        pass
    # CPU 使用率（1 秒采样 /proc/stat；2026-11-19 补，原来没有 CPU 一项）
    try:
        def _cpu_sample():
            with open("/proc/stat", encoding="utf-8") as f:
                v = [int(x) for x in f.readline().split()[1:]]
            idle = v[3] + (v[4] if len(v) > 4 else 0)
            return sum(v), idle
        t1, i1 = _cpu_sample()
        time.sleep(1)
        t2, i2 = _cpu_sample()
        cpu_pct = (1 - (i2 - i1) / max(t2 - t1, 1)) * 100
        if cpu_pct > THRESHOLDS["cpu_pct"]:
            alerts.append(f"[CPU] {cpu_pct:.0f}% used")
    except Exception:
        pass
    # 磁盘
    du = sh("df / | tail -1")
    if du:
        pct = int(du.split()[4].rstrip("%"))
        if pct > THRESHOLDS["disk_pct"]:
            alerts.append(f"[DISK] {pct}% used")
    # PG 连接数
    conns = sh("sudo -u postgres psql -t -c \"SELECT count(*) FROM pg_stat_activity;\" 2>/dev/null")
    if conns.strip().isdigit():
        n = int(conns.strip())
        if n > THRESHOLDS["pg_conns"]:
            alerts.append(f"[PG_CONN] {n} connections")
    # 慢查询 (pg_stat_statements) — 只看最近30分钟有执行的, 避免历史均值残留误报
    #   (2026-08-18 修复: mean_exec_time 是累计均值, reflect 优化前的历史慢调用永远拉高均值 → 恒报31条狼来了)
    slow = sh("sudo -u postgres psql -d mnemosyne -t -c \"SELECT count(*) FROM pg_stat_statements WHERE mean_exec_time > %d AND last_exec_time > NOW() - INTERVAL '30 minutes';\" 2>/dev/null" % THRESHOLDS["slow_ms"])
    if slow.strip().isdigit() and int(slow.strip()) > 0:
        alerts.append(f"[SLOW] {slow.strip()} queries > {THRESHOLDS['slow_ms']}ms (recent 30min)")

    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if alerts:
        msg = f"[{ts}] ⚠️ 水位告警: {'; '.join(alerts)}"
        # 告警去重: 内容与上次相同则不重复刷屏 (仅状态文件记录), 变化/恢复后再报
        STATE = "/tmp/perf_alert.state"
        core = msg.split("]", 1)[1] if "]" in msg else msg
        try:
            last_core = open(STATE, encoding="utf-8", errors="ignore").read().strip()
        except FileNotFoundError:
            last_core = ""
        if core != last_core:
            with open(ALERT_LOG, "a", encoding="utf-8") as f:
                f.write(msg + "\n")
            with open(STATE, "w", encoding="utf-8") as f:
                f.write(core)
            print(msg)
    else:
        # 健康: 清空状态, 下次告警可再报
        try:
            os.remove("/tmp/perf_alert.state")
        except FileNotFoundError:
            pass


if __name__ == "__main__":
    main()

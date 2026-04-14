#!/usr/bin/env python3
"""
personal-finance — 个人财务管理脚本
用法: python3 finance.py <command> [options]
"""

import argparse
import csv
import json
import os
import sys
from datetime import datetime, date
from pathlib import Path

DEFAULT_LEDGER = Path.home() / "finance" / "ledger.csv"
PREFS_FILE = Path.home() / "finance" / "prefs.json"
FIELDNAMES = ["日期", "类型", "金额", "分类", "备注", "账户"]

CATEGORIES_OUT = ["餐饮", "购物", "交通", "住房", "娱乐", "医疗", "教育", "通讯", "旅行", "其他支出"]
CATEGORIES_IN  = ["工资", "奖金", "兼职", "投资收益", "其他收入"]


def ensure_ledger(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
            writer.writeheader()
        print(f"✅ 账本已创建：{path}")


def cmd_init(args):
    ensure_ledger(DEFAULT_LEDGER)
    print("📁 数据目录：~/finance/")
    print("📄 账本文件：~/finance/ledger.csv")
    print("\n使用示例：")
    print("  python3 finance.py add --type 支出 --amount 38.5 --category 餐饮 --note '午餐'")
    print("  python3 finance.py report --month 2026-03")


def cmd_add(args):
    path = Path(args.file) if args.file else DEFAULT_LEDGER
    ensure_ledger(path)
    today = date.today().isoformat()
    row = {
        "日期": args.date or today,
        "类型": args.type,
        "金额": f"{float(args.amount):.2f}",
        "分类": args.category,
        "备注": args.note or "",
        "账户": args.account or "现金",
    }
    with open(path, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writerow(row)
    symbol = "📤" if args.type == "支出" else "📥"
    print(f"{symbol} 已记录：{row['日期']} {args.type} ¥{float(args.amount):.2f} [{args.category}]「{row['备注']}」{row['账户']}")


def load_ledger(path: Path):
    if not path.exists():
        print(f"❌ 账本不存在：{path}，请先运行 init", file=sys.stderr)
        sys.exit(1)
    rows = []
    with open(path, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(row)
    return rows


def cmd_summary(args):
    path = Path(args.file) if args.file else DEFAULT_LEDGER
    rows = load_ledger(path)
    month = args.month or date.today().strftime("%Y-%m")

    filtered = [r for r in rows if r["日期"].startswith(month)]
    if not filtered:
        print(f"📭 {month} 没有找到任何记录")
        return

    income = sum(float(r["金额"]) for r in filtered if r["类型"] == "收入")
    expense = sum(float(r["金额"]) for r in filtered if r["类型"] == "支出")
    net = income - expense

    print(f"\n📊 {month} 收支汇总")
    print(f"{'─'*36}")
    print(f"  💰 总收入：¥{income:>10,.2f}")
    print(f"  💸 总支出：¥{expense:>10,.2f}")
    print(f"  {'✅' if net >= 0 else '⚠️'} 净结余：¥{net:>10,.2f}")
    print(f"{'─'*36}")

    # 分类汇总
    by_cat = {}
    for r in filtered:
        if r["类型"] == "支出":
            by_cat[r["分类"]] = by_cat.get(r["分类"], 0) + float(r["金额"])
    if by_cat:
        print("\n  支出分类：")
        for cat, amt in sorted(by_cat.items(), key=lambda x: -x[1]):
            bar = "█" * int(amt / expense * 20) if expense > 0 else ""
            pct = amt / expense * 100 if expense > 0 else 0
            print(f"  {cat:<8} ¥{amt:>8,.2f}  {pct:4.1f}%  {bar}")


def cmd_report(args):
    """生成月度报告，可选图表输出"""
    path = Path(args.file) if args.file else DEFAULT_LEDGER
    rows = load_ledger(path)
    month = args.month or date.today().strftime("%Y-%m")

    cmd_summary(args)  # 复用 summary

    if args.chart:
        try:
            import matplotlib
            matplotlib.use("Agg")
            import matplotlib.pyplot as plt
            import numpy as np

            plt.rcParams["font.family"] = "PingFang HK"

            filtered = [r for r in rows if r["日期"].startswith(month)]
            by_cat = {}
            for r in filtered:
                if r["类型"] == "支出":
                    by_cat[r["分类"]] = by_cat.get(r["分类"], 0) + float(r["金额"])

            if not by_cat:
                print("  (无支出数据，跳过图表)")
                return

            fig, axes = plt.subplots(1, 2, figsize=(12, 5))
            fig.suptitle(f"{month} 支出报告", fontsize=14)

            # 饼图
            labels = list(by_cat.keys())
            values = list(by_cat.values())
            axes[0].pie(values, labels=labels, autopct="%1.1f%%", startangle=90)
            axes[0].set_title("支出分类占比")

            # 柱状图
            axes[1].barh(labels, values, color="#2196F3")
            axes[1].set_xlabel("金额（元）")
            axes[1].set_title("各类支出金额")
            for i, v in enumerate(values):
                axes[1].text(v, i, f" ¥{v:,.0f}", va="center", fontsize=9)

            plt.tight_layout()
            out = f"/tmp/finance_report_{month}.png"
            plt.savefig(out, dpi=150, bbox_inches="tight")
            print(f"\n  📈 图表已保存：{out}")

        except ImportError:
            print("  ⚠️  生成图表需要 matplotlib：pip3 install matplotlib")


def cmd_top(args):
    path = Path(args.file) if args.file else DEFAULT_LEDGER
    rows = load_ledger(path)
    t = args.type or "支出"
    limit = int(args.limit) if args.limit else 10
    filtered = [r for r in rows if r["类型"] == t]
    filtered.sort(key=lambda r: float(r["金额"]), reverse=True)
    print(f"\n💸 金额最高的 {limit} 笔{t}：")
    print(f"  {'日期':<12} {'金额':>10} {'分类':<8} {'备注':<20} {'账户'}")
    print(f"  {'─'*60}")
    for r in filtered[:limit]:
        print(f"  {r['日期']:<12} ¥{float(r['金额']):>8,.2f} {r['分类']:<8} {r['备注']:<20} {r['账户']}")


def cmd_goal(args):
    prefs_path = PREFS_FILE
    prefs_path.parent.mkdir(parents=True, exist_ok=True)
    goals = {}
    if prefs_path.exists():
        with open(prefs_path) as f:
            data = json.load(f)
            goals = data.get("goals", {})

    if args.status:
        if not goals:
            print("📭 尚未设置任何储蓄目标")
            return
        print("\n🎯 储蓄目标追踪：")
        for name, g in goals.items():
            saved = g.get("saved", 0)
            target = g["target"]
            pct = saved / target * 100
            bar = "█" * int(pct / 5) + "░" * (20 - int(pct / 5))
            print(f"\n  {name}")
            print(f"  目标: ¥{target:,.0f}  已存: ¥{saved:,.0f}  进度: {pct:.1f}%")
            print(f"  [{bar}]")
            print(f"  截止: {g.get('deadline', '未设置')}")
        return

    if args.name and args.target:
        goals[args.name] = {
            "target": float(args.target),
            "saved": 0,
            "deadline": args.deadline or "未设置",
            "created": date.today().isoformat(),
        }
        with open(prefs_path, "w") as f:
            json.dump({"goals": goals}, f, ensure_ascii=False, indent=2)
        print(f"✅ 已设置目标：{args.name}，目标金额 ¥{float(args.target):,.0f}，截止 {args.deadline or '未设置'}")


def cmd_import(args):
    """简单的支付宝/微信账单导入（CSV格式）"""
    source = args.source or "generic"
    out_path = Path(args.output) if args.output else DEFAULT_LEDGER
    ensure_ledger(out_path)

    imported = 0
    skipped = 0
    with open(args.file, encoding="utf-8-sig") as f:
        content = f.read()

    # 跳过支付宝/微信的头部注释行
    lines = [l for l in content.splitlines() if not l.startswith("-") and not l.startswith("#") and l.strip()]

    reader = csv.DictReader(lines)
    with open(out_path, "a", newline="", encoding="utf-8") as out_f:
        writer = csv.DictWriter(out_f, fieldnames=FIELDNAMES)
        for row in reader:
            try:
                if source == "alipay":
                    dt = row.get("交易时间", row.get("创建时间", ""))[:10]
                    t = "收入" if "收入" in row.get("收/支", "") else "支出"
                    amt = row.get("金额（元）", row.get("金额", "0")).replace(",", "")
                    cat = row.get("交易分类", "其他支出")
                    note = row.get("交易对方", "") + " " + row.get("商品名称", "")
                elif source == "wechat":
                    dt = row.get("交易时间", "")[:10]
                    t = "收入" if row.get("收/付款方式", "") == "/"  else "支出"
                    amt = row.get("金额(元)", "0").replace("¥", "").replace(",", "")
                    cat = row.get("交易类型", "其他支出")
                    note = row.get("交易对方", "") + " " + row.get("商品", "")
                else:
                    dt = list(row.values())[0]
                    t = list(row.values())[1]
                    amt = list(row.values())[2]
                    cat = list(row.values())[3] if len(row) > 3 else "其他"
                    note = list(row.values())[4] if len(row) > 4 else ""

                if not dt or not amt:
                    skipped += 1
                    continue

                writer.writerow({
                    "日期": dt,
                    "类型": t,
                    "金额": f"{float(amt):.2f}",
                    "分类": cat.strip(),
                    "备注": note.strip()[:50],
                    "账户": source,
                })
                imported += 1
            except Exception:
                skipped += 1

    print(f"✅ 导入完成：成功 {imported} 条，跳过 {skipped} 条")
    print(f"   账本路径：{out_path}")


def main():
    parser = argparse.ArgumentParser(description="个人财务管理工具（中文版）")
    parser.add_argument("--file", help="指定账本路径（默认 ~/finance/ledger.csv）")
    sub = parser.add_subparsers(dest="cmd")

    sub.add_parser("init", help="初始化账本")

    p_add = sub.add_parser("add", help="记录一笔账")
    p_add.add_argument("--type", required=True, choices=["收入", "支出"])
    p_add.add_argument("--amount", required=True)
    p_add.add_argument("--category", required=True)
    p_add.add_argument("--note", default="")
    p_add.add_argument("--account", default="现金")
    p_add.add_argument("--date", default=None)

    p_sum = sub.add_parser("summary", help="收支汇总")
    p_sum.add_argument("--month")

    p_rep = sub.add_parser("report", help="月度报告")
    p_rep.add_argument("--month")
    p_rep.add_argument("--chart", action="store_true")

    p_top = sub.add_parser("top", help="最大支出/收入")
    p_top.add_argument("--type", default="支出")
    p_top.add_argument("--limit", default=10)

    p_goal = sub.add_parser("goal", help="储蓄目标管理")
    p_goal.add_argument("--name")
    p_goal.add_argument("--target")
    p_goal.add_argument("--deadline")
    p_goal.add_argument("--status", action="store_true")

    p_imp = sub.add_parser("import", help="导入外部账单")
    p_imp.add_argument("--file", required=True)
    p_imp.add_argument("--source", choices=["alipay", "wechat", "generic"], default="generic")
    p_imp.add_argument("--output")

    sub.add_parser("trend", help="储蓄趋势（近N个月）").add_argument("--months", type=int, default=6)

    args = parser.parse_args()
    dispatch = {
        "init": cmd_init, "add": cmd_add, "summary": cmd_summary,
        "report": cmd_report, "top": cmd_top, "goal": cmd_goal,
        "import": cmd_import,
    }
    if args.cmd in dispatch:
        dispatch[args.cmd](args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
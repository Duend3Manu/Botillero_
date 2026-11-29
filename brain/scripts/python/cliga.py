# -*- coding: utf-8 -*-
"""Grupos de la Copa de la Liga (campeonatochileno.cl)."""
import sys

import requests
from bs4 import BeautifulSoup

if sys.stdout.encoding != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')

URL = "https://www.campeonatochileno.cl/ligas/copa-de-la-liga/"
HEADERS = {"User-Agent": "Mozilla/5.0"}


def main():
    try:
        r = requests.get(URL, headers=HEADERS, timeout=20)
        r.raise_for_status()
    except Exception as e:
        print(f"⚠️ Error al obtener los grupos de la Copa de la Liga: {e}")
        return

    soup = BeautifulSoup(r.text, "html.parser")
    grupos = []

    for h4 in soup.find_all("h4"):
        group_title = h4.text.strip()
        if "Grupo" not in group_title:
            continue

        table_container = h4.find_next_sibling("div")
        while table_container and table_container.name != "h4":
            headers_elements = table_container.find_all(
                "div", class_=lambda c: c and "anwp-grid-table__th" in c
            )
            if headers_elements:
                columns_names = [th.text.strip() for th in headers_elements if th.text.strip()]
                if "Club" in columns_names and "PT" in columns_names:
                    cols = columns_names
                    col_count = len(cols)

                    grid_div = (
                        table_container
                        if "anwp-grid-table" in table_container.get("class", [])
                        else table_container.find(
                            "div",
                            class_=lambda c: c and "anwp-grid-table" in c and "wrapper" not in c,
                        )
                    )

                    if grid_div:
                        cells = grid_div.find_all("div", recursive=False)
                        raw_texts = []
                        for cell in cells:
                            if cell.name == "div":
                                a_tag = cell.find("a", class_=lambda c: c and "anwp-link" in c)
                                if a_tag:
                                    raw_texts.append(a_tag.text.strip())
                                else:
                                    raw_texts.append(cell.get_text(" ", strip=True))

                        clean_data = [t for t in raw_texts if t and t not in ("▲", "▼", "-", "=")]
                        try:
                            pt_idx = clean_data.index("PT")
                        except ValueError:
                            break

                        data_only = clean_data[pt_idx + 1:]
                        teams = []
                        for i in range(0, len(data_only), col_count):
                            chunk = data_only[i:i + col_count]
                            if len(chunk) < col_count:
                                break
                            pos = chunk[0].replace("▲", "").replace("▼", "").strip()
                            teams.append({"pos": pos, "club": chunk[1], "pts": chunk[-1]})

                        grupos.append({"name": group_title, "teams": teams})
                    break
            table_container = table_container.find_next_sibling()

    if not grupos:
        print("ℹ️ No se encontraron los grupos de la Copa de la Liga.")
        return

    print("🏆 *Grupos Copa de la Liga* 🏆")
    for g in grupos:
        print(f"\n*{g['name']}*")
        for i, t in enumerate(g["teams"][:4]):
            nom = (t["club"][:22] + "..") if len(t["club"]) > 24 else t["club"]
            emoji = "🟢" if i < 2 else "⚪"
            print(f"{emoji} `{str(t['pos']) + '.':<3} {nom:<24} {str(t['pts']):>3}pts`")


if __name__ == "__main__":
    main()

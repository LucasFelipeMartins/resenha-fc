#!/usr/bin/env bash
# Baixa só os arquivos de dados usados por build_data.py (clone parcial, sem histórico).
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p datasets && cd datasets

get() { # repo pasta arquivo...
  local repo=$1 dir=$2; shift 2
  [ -d "$dir" ] || git clone -q --depth 1 --filter=blob:none --no-checkout "https://github.com/$repo.git" "$dir"
  (cd "$dir" && git checkout HEAD -- "$@")
}

get BafanaCode/Advanced-Data-Analysis-and-Visualization-fc24-analysis BafanaCode_Advanced-Data-Analysis-and-Visualization-fc24-analysis male_players.csv
get BBBtp/FC25-players-dataset BBBtp_FC25-players-dataset data/male_players.csv
get ismailoksuz/EAFC26-DataHub ismailoksuz_EAFC26-DataHub data/players.csv
get mattabelhom/fc-27-players-dataset mattabelhom_fc-27-players-dataset fc27-players-2026-10-11.csv
get Big-Data-FC/datasets Big-Data-FC_datasets 07.csv 08.csv 09.csv 10.csv 11.csv 12.csv 13.csv 14.csv
get harshkava/PES-Player-analysis-using-Deep-learning harshkava_PES-Player-analysis-using-Deep-learning datasets/PES2019.csv
get g4seek/pes2020 g4seek_pes2020 data/result.txt "实况足球2020.xlsx"
echo "Pronto: datasets/ preenchido. Agora rode: python3 scripts/build_data.py"

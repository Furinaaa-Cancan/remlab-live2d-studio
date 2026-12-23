#!/bin/zsh
# 十个人、各种情况整条考一遍：./全跑.sh 新 | 转 | 无 …
H=${0:A:h};cd "${0:A:h}/../..";setopt nullglob;O=_tmp/sota;for m in $@;do case $m in 新|旧) t=$m;;转) t=新转;;无) t=新无;;旧转|旧情|新情|新嘴情) t=$m;;敞) t=新敞;;esac;rm -f $O/out_${t}_[0-9]*.json;done;   # 先删旧成绩，跑坏了就没有成绩，不会读到上一轮的
P=($(ls _tmp/sota/js_*.json | sed 's/.*js_//;s/.json//'))
for i in 1 3 5 7 9;do (for m in $@;do case $m in 新) nice node $H/整条.js $P[$i] $P[$i+1];;转) CROSS=1 nice node $H/整条.js $P[$i] $P[$i+1];;旧转) OLD=1 CROSS=1 nice node $H/整条.js $P[$i] $P[$i+1];;旧情) OLD=1 EMO=1 nice node $H/整条.js $P[$i] $P[$i+1];;新情) EMO=1 nice node $H/整条.js $P[$i] $P[$i+1];;新嘴情) EMO=1 MOUTH=1 nice node $H/整条.js $P[$i] $P[$i+1];;敞) NOGATE=1 nice node $H/整条.js $P[$i] $P[$i+1];;无) NOG=1 nice node $H/整条.js $P[$i] $P[$i+1];;旧) OLD=1 nice node $H/整条.js $P[$i] $P[$i+1];;esac;done >/dev/null)& done;wait

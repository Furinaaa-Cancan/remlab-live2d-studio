# 试单边.sh 标签 总量权重 转动代价 死区1 死区2
cd "$(dirname "$0")/../.."; T=_tmp; W=GLR对比_20261222; t=$1; shift; python3 -B $W/工程/改单边.py $T/live_$t.js "$@" || exit 1; mkdir -p $W/数据/$t
[ $t = 0 ] && mkdir -p $W/数据; for k in p0 p1 p2 d0 d1 d2 t0 t1 t2 r1 r2; do [ ${k:0:1} = p ] && d=weak || d=tongue; LIVE=$T/live_$t.js node $W/工程/现在的.js $T/$d/$k.json $W/数据/$t/${k}_现在.json >/dev/null; done

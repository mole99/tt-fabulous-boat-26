MAKEFILE_DIR := $(shell dirname $(realpath $(firstword $(MAKEFILE_LIST))))

PDK_ROOT ?= ~/.ciel
PDK ?= gf180mcuD
PDK_FAMILY ?= gf180mcu
TOP ?= gf180mcu_leo_ip__boat_credits

PRBOUNDARY = "0/0"
METAL4 = "46/0"
METAL3 = "42/0"
METAL2 = "36/0"
METAL1 = "34/0"
NOFILL = "111/5"

all: logo drc
.PHONY: all

logo:
	python3 script/make_gds.py image/${TOP}.png gds/${TOP}.gds --cellname ${TOP} --invert-alpha --merge --pixel-size 0.28 --height 140 --foreground ${METAL4} ${METAL3} ${METAL2} ${METAL1} --boundary ${PRBOUNDARY} ${NOFILL} \
	--lib lib/${TOP}.lib \
	--lef lef/${TOP}.lef \
	--vh  vh/${TOP}.vh
.PHONY: logo

drc:
	PDK_ROOT=${PDK_ROOT} PDK=${PDK} klayout -b -zz -r ${PDK_ROOT}/${PDK}/libs.tech/klayout/tech/drc/${PDK_FAMILY}.drc -rd input=gds/${TOP}.gds -rd report=report.lyrdb -rd decks="all,-density"
.PHONY: drc

# T703 ingress sweep — derived tables

216 timed cells (2 OS x 3 timing arms x 36 scenarios); each cell pools 3 host files x 3 samples = 9 measurements. longest_ns/p99_ns/p999_ns/cycle_ns are the median of the pooled samples; max_longest_ns is the worst sample and feeds the problem check. ns.

## arm `production`

### os `linux`

| segments | wave | position | size | longest_ns | p99_ns | p999_ns | cycle_ns | max_longest_ns |
|---|---|---|---|---|---|---|---|---|
| 16 | dense | first | 1024 | 2658516 | 171 | 331 | 5257621 | 5531183 |
| 16 | dense | first | 64 | 229838 | 60 | 81 | 3093767 | 634699 |
| 16 | dense | last | 1024 | 2856345 | 300 | 431 | 5247836 | 6339030 |
| 16 | dense | last | 64 | 2970227 | 60 | 100 | 5738820 | 8441335 |
| 16 | dense | none | 1024 | 2827471 | 50 | 511 | 5465349 | 6669549 |
| 16 | dense | none | 64 | 2856535 | 50 | 1012 | 5393957 | 8330099 |
| 16 | sparse | first | 1024 | 1485269 | 60 | 561 | 2056594 | 3699191 |
| 16 | sparse | first | 64 | 1491899 | 60 | 2644 | 1992978 | 3051374 |
| 16 | sparse | last | 1024 | 1566642 | 60 | 540 | 2075493 | 4135249 |
| 16 | sparse | last | 64 | 1602316 | 60 | 1828 | 2013098 | 3835669 |
| 16 | sparse | none | 1024 | 1612722 | 50 | 531 | 2185539 | 3867383 |
| 16 | sparse | none | 64 | 1655085 | 60 | 1098 | 2041401 | 5102918 |
| 4 | dense | first | 1024 | 497123 | 80 | 170 | 1279828 | 1347742 |
| 4 | dense | first | 64 | 214967 | 60 | 88 | 1405891 | 625692 |
| 4 | dense | last | 1024 | 646439 | 190 | 340 | 1326309 | 1553599 |
| 4 | dense | last | 64 | 721202 | 60 | 70 | 1903521 | 1829102 |
| 4 | dense | none | 1024 | 690356 | 50 | 210 | 1653454 | 1661353 |
| 4 | dense | none | 64 | 694531 | 60 | 509 | 1459460 | 1540493 |
| 4 | sparse | first | 1024 | 322599 | 100 | 260 | 806261 | 851739 |
| 4 | sparse | first | 64 | 314036 | 128 | 1963 | 724527 | 813151 |
| 4 | sparse | last | 1024 | 415189 | 100 | 350 | 794323 | 1141835 |
| 4 | sparse | last | 64 | 422730 | 130 | 801 | 719900 | 1153208 |
| 4 | sparse | none | 1024 | 413105 | 50 | 501 | 882826 | 1114908 |
| 4 | sparse | none | 64 | 432896 | 60 | 1382 | 713881 | 1131541 |
| 64 | dense | first | 1024 | 11124935 | 90 | 210 | 20637729 | 33094553 |
| 64 | dense | first | 64 | 234976 | 60 | 90 | 9568556 | 675613 |
| 64 | dense | last | 1024 | 11288953 | 301 | 491 | 21429748 | 33305035 |
| 64 | dense | last | 64 | 11347563 | 60 | 120 | 21095241 | 33558447 |
| 64 | dense | none | 1024 | 11500814 | 50 | 750 | 20570131 | 33297747 |
| 64 | dense | none | 64 | 11431692 | 50 | 1973 | 21260721 | 33307967 |
| 64 | sparse | first | 1024 | 5805761 | 60 | 972 | 6714476 | 15190177 |
| 64 | sparse | first | 64 | 5828767 | 60 | 2694 | 6668078 | 15118985 |
| 64 | sparse | last | 1024 | 5921426 | 60 | 551 | 6781187 | 15272404 |
| 64 | sparse | last | 64 | 5994887 | 60 | 2093 | 6719394 | 15320828 |
| 64 | sparse | none | 1024 | 5940064 | 50 | 811 | 6857383 | 15558234 |
| 64 | sparse | none | 64 | 5898623 | 60 | 2273 | 6594486 | 15505429 |

### os `windows`

| segments | wave | position | size | longest_ns | p99_ns | p999_ns | cycle_ns | max_longest_ns |
|---|---|---|---|---|---|---|---|---|
| 16 | dense | first | 1024 | 10138700 | 200 | 500 | 14431400 | 16465400 |
| 16 | dense | first | 64 | 727600 | 100 | 100 | 4991600 | 4355000 |
| 16 | dense | last | 1024 | 10838000 | 200 | 500 | 14446200 | 20442600 |
| 16 | dense | last | 64 | 10932700 | 100 | 200 | 16271800 | 18076400 |
| 16 | dense | none | 1024 | 10363300 | 200 | 500 | 14629200 | 18331100 |
| 16 | dense | none | 64 | 10512300 | 100 | 400 | 14575200 | 17879600 |
| 16 | sparse | first | 1024 | 5818700 | 100 | 1300 | 7224600 | 6269400 |
| 16 | sparse | first | 64 | 5843800 | 100 | 600 | 6894400 | 6093100 |
| 16 | sparse | last | 1024 | 6154400 | 200 | 500 | 7394300 | 10026100 |
| 16 | sparse | last | 64 | 6311200 | 100 | 800 | 6974200 | 7320100 |
| 16 | sparse | none | 1024 | 6168400 | 200 | 500 | 7266500 | 12098100 |
| 16 | sparse | none | 64 | 6291300 | 100 | 400 | 6950500 | 6459500 |
| 4 | dense | first | 1024 | 1955100 | 200 | 400 | 3850000 | 3534800 |
| 4 | dense | first | 64 | 768700 | 100 | 200 | 2785100 | 1341600 |
| 4 | dense | last | 1024 | 2888300 | 200 | 500 | 4138000 | 4263800 |
| 4 | dense | last | 64 | 2673600 | 100 | 200 | 4533400 | 4871000 |
| 4 | dense | none | 1024 | 2651900 | 200 | 500 | 4625800 | 4478800 |
| 4 | dense | none | 64 | 2576300 | 100 | 400 | 3891200 | 4435400 |
| 4 | sparse | first | 1024 | 1623000 | 200 | 800 | 3069900 | 2596700 |
| 4 | sparse | first | 64 | 1413800 | 200 | 700 | 2486800 | 2517000 |
| 4 | sparse | last | 1024 | 1884400 | 200 | 800 | 2713300 | 3337800 |
| 4 | sparse | last | 64 | 1957600 | 200 | 600 | 2492100 | 4344900 |
| 4 | sparse | none | 1024 | 2177500 | 200 | 500 | 3306200 | 3498300 |
| 4 | sparse | none | 64 | 1914700 | 100 | 400 | 2445800 | 3680200 |
| 64 | dense | first | 1024 | 41998800 | 200 | 500 | 56045300 | 70577500 |
| 64 | dense | first | 64 | 857500 | 100 | 100 | 13908100 | 1796100 |
| 64 | dense | last | 1024 | 42161900 | 200 | 700 | 57743200 | 71234500 |
| 64 | dense | last | 64 | 43046100 | 100 | 100 | 58225900 | 72148200 |
| 64 | dense | none | 1024 | 46885200 | 200 | 1900 | 66297900 | 70699100 |
| 64 | dense | none | 64 | 41964100 | 100 | 800 | 55382000 | 72553700 |
| 64 | sparse | first | 1024 | 7260800 | 200 | 1700 | 9487000 | 7989400 |
| 64 | sparse | first | 64 | 6696500 | 100 | 1700 | 8103700 | 7194000 |
| 64 | sparse | last | 1024 | 6510700 | 200 | 1500 | 8238200 | 7602000 |
| 64 | sparse | last | 64 | 7131800 | 100 | 1300 | 8592200 | 8683000 |
| 64 | sparse | none | 1024 | 6683600 | 200 | 1500 | 8438600 | 7767900 |
| 64 | sparse | none | 64 | 7166300 | 100 | 700 | 8569800 | 10792000 |

## arm `production-fast`

### os `linux`

| segments | wave | position | size | longest_ns | p99_ns | p999_ns | cycle_ns | max_longest_ns |
|---|---|---|---|---|---|---|---|---|
| 16 | dense | first | 1024 | 3005738 | 191 | 782 | 5619357 | 5853074 |
| 16 | dense | first | 64 | 339570 | 140 | 211 | 3301434 | 564031 |
| 16 | dense | last | 1024 | 3104433 | 241 | 1312 | 5611277 | 8245119 |
| 16 | dense | last | 64 | 3173746 | 140 | 211 | 6156331 | 5687860 |
| 16 | dense | none | 1024 | 3090129 | 90 | 260 | 6002484 | 5567851 |
| 16 | dense | none | 64 | 3061358 | 50 | 100 | 5646209 | 6728486 |
| 16 | sparse | first | 1024 | 1433740 | 90 | 991 | 2027119 | 3658749 |
| 16 | sparse | first | 64 | 1387030 | 57 | 490 | 1931305 | 2758386 |
| 16 | sparse | last | 1024 | 1463727 | 90 | 460 | 1946157 | 3977550 |
| 16 | sparse | last | 64 | 1497938 | 58 | 501 | 1896361 | 3839141 |
| 16 | sparse | none | 1024 | 1498870 | 90 | 225 | 2069123 | 3837027 |
| 16 | sparse | none | 64 | 1486250 | 50 | 136 | 1879949 | 3788015 |
| 4 | dense | first | 1024 | 459866 | 210 | 441 | 1283190 | 1248058 |
| 4 | dense | first | 64 | 342053 | 140 | 170 | 1558375 | 702164 |
| 4 | dense | last | 1024 | 581560 | 230 | 501 | 1299154 | 1625979 |
| 4 | dense | last | 64 | 830888 | 140 | 210 | 2022863 | 2491252 |
| 4 | dense | none | 1024 | 716675 | 90 | 180 | 1666463 | 1703333 |
| 4 | dense | none | 64 | 719429 | 50 | 90 | 1518710 | 1708814 |
| 4 | sparse | first | 1024 | 304572 | 90 | 651 | 777337 | 820522 |
| 4 | sparse | first | 64 | 288277 | 58 | 742 | 661452 | 767094 |
| 4 | sparse | last | 1024 | 408708 | 90 | 621 | 770024 | 1137943 |
| 4 | sparse | last | 64 | 397902 | 60 | 1101 | 687623 | 922626 |
| 4 | sparse | none | 1024 | 396500 | 90 | 200 | 852962 | 919765 |
| 4 | sparse | none | 64 | 400687 | 50 | 96 | 695002 | 1145118 |
| 64 | dense | first | 1024 | 12222096 | 250 | 791 | 21526324 | 37345481 |
| 64 | dense | first | 64 | 346961 | 140 | 210 | 10223179 | 696978 |
| 64 | dense | last | 1024 | 12305081 | 250 | 1252 | 22129447 | 36858495 |
| 64 | dense | last | 64 | 12414107 | 140 | 230 | 22220174 | 38565335 |
| 64 | dense | none | 1024 | 12377341 | 90 | 330 | 22219763 | 36851373 |
| 64 | dense | none | 64 | 12507979 | 50 | 170 | 21965037 | 37032502 |
| 64 | sparse | first | 1024 | 5753642 | 90 | 320 | 6619213 | 14658320 |
| 64 | sparse | first | 64 | 5746601 | 50 | 181 | 6491119 | 14789810 |
| 64 | sparse | last | 1024 | 5870148 | 90 | 318 | 6581666 | 15254391 |
| 64 | sparse | last | 64 | 5920694 | 59 | 200 | 6575466 | 15115718 |
| 64 | sparse | none | 1024 | 5950169 | 90 | 289 | 6793656 | 15027869 |
| 64 | sparse | none | 64 | 5978893 | 50 | 201 | 6710701 | 15455125 |

### os `windows`

| segments | wave | position | size | longest_ns | p99_ns | p999_ns | cycle_ns | max_longest_ns |
|---|---|---|---|---|---|---|---|---|
| 16 | dense | first | 1024 | 10051900 | 500 | 1000 | 14488400 | 17855800 |
| 16 | dense | first | 64 | 873700 | 200 | 300 | 5427300 | 1265000 |
| 16 | dense | last | 1024 | 10572200 | 400 | 800 | 14880600 | 18313900 |
| 16 | dense | last | 64 | 10779400 | 200 | 300 | 15085400 | 19926900 |
| 16 | dense | none | 1024 | 10609200 | 200 | 500 | 14895200 | 18365900 |
| 16 | dense | none | 64 | 10642300 | 100 | 200 | 14404200 | 26987200 |
| 16 | sparse | first | 1024 | 5845200 | 200 | 800 | 7457400 | 6243300 |
| 16 | sparse | first | 64 | 6030200 | 100 | 900 | 7015900 | 15596300 |
| 16 | sparse | last | 1024 | 6138700 | 200 | 900 | 7369500 | 6810500 |
| 16 | sparse | last | 64 | 6236700 | 100 | 700 | 6979100 | 6598600 |
| 16 | sparse | none | 1024 | 6311800 | 200 | 400 | 7394900 | 6488300 |
| 16 | sparse | none | 64 | 6230800 | 100 | 200 | 6910300 | 7550300 |
| 4 | dense | first | 1024 | 1981400 | 500 | 1100 | 3957600 | 3427300 |
| 4 | dense | first | 64 | 849400 | 200 | 400 | 2688000 | 1194400 |
| 4 | dense | last | 1024 | 2696500 | 500 | 1000 | 3898000 | 4412600 |
| 4 | dense | last | 64 | 2871900 | 200 | 300 | 4759800 | 4726900 |
| 4 | dense | none | 1024 | 2638100 | 200 | 400 | 4270000 | 4673200 |
| 4 | dense | none | 64 | 2629600 | 100 | 200 | 3970800 | 4481800 |
| 4 | sparse | first | 1024 | 1421800 | 200 | 800 | 2687900 | 2419900 |
| 4 | sparse | first | 64 | 1399100 | 100 | 900 | 2426200 | 2467900 |
| 4 | sparse | last | 1024 | 1885700 | 200 | 900 | 2669900 | 3351100 |
| 4 | sparse | last | 64 | 1899000 | 100 | 900 | 2443700 | 3197500 |
| 4 | sparse | none | 1024 | 1886700 | 200 | 500 | 2788600 | 3948500 |
| 4 | sparse | none | 64 | 1882100 | 100 | 200 | 2417300 | 3594400 |
| 64 | dense | first | 1024 | 35573000 | 400 | 900 | 49371000 | 68428100 |
| 64 | dense | first | 64 | 848700 | 200 | 300 | 14335000 | 1266800 |
| 64 | dense | last | 1024 | 35730200 | 500 | 900 | 50148500 | 86255400 |
| 64 | dense | last | 64 | 35862700 | 200 | 300 | 50866800 | 68554100 |
| 64 | dense | none | 1024 | 35893200 | 100 | 800 | 49276800 | 74641000 |
| 64 | dense | none | 64 | 36703300 | 100 | 200 | 54030200 | 83113400 |
| 64 | sparse | first | 1024 | 13273800 | 100 | 500 | 14768100 | 16478600 |
| 64 | sparse | first | 64 | 12525100 | 100 | 300 | 13820000 | 17792700 |
| 64 | sparse | last | 1024 | 12353800 | 100 | 1500 | 13842300 | 16302000 |
| 64 | sparse | last | 64 | 13500900 | 100 | 200 | 14975000 | 16009900 |
| 64 | sparse | none | 1024 | 12361800 | 100 | 600 | 13966900 | 16083400 |
| 64 | sparse | none | 64 | 13187500 | 100 | 200 | 14617600 | 15858700 |

## arm `mimalloc`

### os `linux`

| segments | wave | position | size | longest_ns | p99_ns | p999_ns | cycle_ns | max_longest_ns |
|---|---|---|---|---|---|---|---|---|
| 16 | dense | first | 1024 | 1823 | 197 | 667 | 4746377 | 12877 |
| 16 | dense | first | 64 | 5328 | 51 | 881 | 5167374 | 10105 |
| 16 | dense | last | 1024 | 1152 | 190 | 460 | 5236164 | 13242 |
| 16 | dense | last | 64 | 7432 | 31 | 834 | 5787344 | 13623 |
| 16 | dense | none | 1024 | 2108 | 211 | 512 | 5472900 | 11937 |
| 16 | dense | none | 64 | 1713 | 124 | 550 | 5158330 | 14220 |
| 16 | sparse | first | 1024 | 89035 | 226 | 691 | 703656 | 269608 |
| 16 | sparse | first | 64 | 1544 | 114 | 444 | 416536 | 11918 |
| 16 | sparse | last | 1024 | 87182 | 210 | 530 | 662446 | 247432 |
| 16 | sparse | last | 64 | 1111 | 118 | 373 | 456963 | 16314 |
| 16 | sparse | none | 1024 | 94539 | 222 | 621 | 690006 | 254467 |
| 16 | sparse | none | 64 | 1412 | 103 | 320 | 439154 | 16324 |
| 4 | dense | first | 1024 | 1132 | 240 | 551 | 1412135 | 2753 |
| 4 | dense | first | 64 | 4404 | 31 | 1159 | 2305023 | 17186 |
| 4 | dense | last | 1024 | 1652 | 224 | 458 | 1347139 | 35051 |
| 4 | dense | last | 64 | 2534 | 31 | 549 | 2220281 | 7352 |
| 4 | dense | none | 1024 | 1312 | 190 | 350 | 1656641 | 11437 |
| 4 | dense | none | 64 | 1647 | 87 | 410 | 1523930 | 20350 |
| 4 | sparse | first | 1024 | 103236 | 225 | 818 | 599074 | 264967 |
| 4 | sparse | first | 64 | 1493 | 90 | 471 | 323536 | 1627 |
| 4 | sparse | last | 1024 | 101183 | 200 | 541 | 573418 | 217998 |
| 4 | sparse | last | 64 | 671 | 90 | 411 | 332161 | 17276 |
| 4 | sparse | none | 1024 | 103359 | 190 | 521 | 509432 | 233813 |
| 4 | sparse | none | 64 | 1302 | 80 | 381 | 328597 | 12138 |
| 64 | dense | first | 1024 | 11808 | 181 | 1121 | 14565634 | 15608 |
| 64 | dense | first | 64 | 4377 | 31 | 925 | 16816788 | 8762 |
| 64 | dense | last | 1024 | 13170 | 190 | 1042 | 18770248 | 31425 |
| 64 | dense | last | 64 | 2704 | 31 | 671 | 18844331 | 9975 |
| 64 | dense | none | 1024 | 2463 | 181 | 381 | 19386221 | 8710 |
| 64 | dense | none | 64 | 3095 | 85 | 490 | 19303925 | 4747 |
| 64 | sparse | first | 1024 | 84237 | 201 | 986 | 746570 | 261909 |
| 64 | sparse | first | 64 | 81714 | 90 | 471 | 594740 | 251229 |
| 64 | sparse | last | 1024 | 90627 | 200 | 721 | 670435 | 234918 |
| 64 | sparse | last | 64 | 81163 | 90 | 431 | 551635 | 262168 |
| 64 | sparse | none | 1024 | 88871 | 190 | 540 | 738390 | 236236 |
| 64 | sparse | none | 64 | 631 | 88 | 301 | 425197 | 1495 |

### os `windows`

| segments | wave | position | size | longest_ns | p99_ns | p999_ns | cycle_ns | max_longest_ns |
|---|---|---|---|---|---|---|---|---|
| 16 | dense | first | 1024 | 2300 | 300 | 900 | 5312000 | 23700 |
| 16 | dense | first | 64 | 4800 | 100 | 1000 | 8506300 | 11600 |
| 16 | dense | last | 1024 | 2200 | 300 | 800 | 6384700 | 17400 |
| 16 | dense | last | 64 | 9600 | 100 | 1000 | 8157900 | 73600 |
| 16 | dense | none | 1024 | 2100 | 300 | 600 | 7425500 | 45400 |
| 16 | dense | none | 64 | 2100 | 300 | 700 | 6814900 | 3900 |
| 16 | sparse | first | 1024 | 7700 | 5600 | 6300 | 1269200 | 50700 |
| 16 | sparse | first | 64 | 8500 | 300 | 2300 | 642600 | 20000 |
| 16 | sparse | last | 1024 | 10600 | 5600 | 7300 | 1285200 | 28700 |
| 16 | sparse | last | 64 | 9600 | 400 | 1200 | 727800 | 38500 |
| 16 | sparse | none | 1024 | 12100 | 5700 | 7200 | 1322500 | 71700 |
| 16 | sparse | none | 64 | 11700 | 400 | 1700 | 737900 | 33500 |
| 4 | dense | first | 1024 | 3000 | 300 | 700 | 1924900 | 15500 |
| 4 | dense | first | 64 | 4500 | 100 | 1300 | 2746300 | 29900 |
| 4 | dense | last | 1024 | 1900 | 300 | 600 | 1773600 | 26600 |
| 4 | dense | last | 64 | 5900 | 100 | 900 | 2855100 | 25300 |
| 4 | dense | none | 1024 | 1500 | 300 | 600 | 2110200 | 23000 |
| 4 | dense | none | 64 | 1800 | 200 | 600 | 1839600 | 2600 |
| 4 | sparse | first | 1024 | 9200 | 5600 | 6500 | 968800 | 36000 |
| 4 | sparse | first | 64 | 8100 | 400 | 2000 | 594300 | 31700 |
| 4 | sparse | last | 1024 | 8300 | 5500 | 6100 | 982500 | 41600 |
| 4 | sparse | last | 64 | 9800 | 300 | 700 | 576900 | 21600 |
| 4 | sparse | none | 1024 | 9600 | 5600 | 6400 | 1202300 | 282400 |
| 4 | sparse | none | 64 | 10500 | 300 | 1200 | 557500 | 31400 |
| 64 | dense | first | 1024 | 11600 | 400 | 1200 | 27567400 | 37900 |
| 64 | dense | first | 64 | 8500 | 100 | 1400 | 23329800 | 31400 |
| 64 | dense | last | 1024 | 12300 | 300 | 1800 | 27871900 | 21000 |
| 64 | dense | last | 64 | 8300 | 100 | 2000 | 30154400 | 15100 |
| 64 | dense | none | 1024 | 3700 | 300 | 700 | 24156200 | 27500 |
| 64 | dense | none | 64 | 3800 | 300 | 800 | 21030500 | 23900 |
| 64 | sparse | first | 1024 | 16000 | 5600 | 7100 | 1135800 | 33700 |
| 64 | sparse | first | 64 | 9200 | 400 | 1700 | 647000 | 28100 |
| 64 | sparse | last | 1024 | 16600 | 5600 | 7000 | 1155500 | 46100 |
| 64 | sparse | last | 64 | 9700 | 300 | 3200 | 634100 | 46700 |
| 64 | sparse | none | 1024 | 12700 | 5700 | 7300 | 1315900 | 30200 |
| 64 | sparse | none | 64 | 9700 | 300 | 1100 | 597200 | 20700 |

## preregistered problem check

verdict: PROBLEM

production max_longest_ns strictly > 1000000 ns on either OS: 67 cell(s)
- PROBLEM linux segments 16 wave dense position first size 1024 max_longest_ns 5531183
- PROBLEM linux segments 16 wave dense position last size 1024 max_longest_ns 6339030
- PROBLEM linux segments 16 wave dense position last size 64 max_longest_ns 8441335
- PROBLEM linux segments 16 wave dense position none size 1024 max_longest_ns 6669549
- PROBLEM linux segments 16 wave dense position none size 64 max_longest_ns 8330099
- PROBLEM linux segments 16 wave sparse position first size 1024 max_longest_ns 3699191
- PROBLEM linux segments 16 wave sparse position first size 64 max_longest_ns 3051374
- PROBLEM linux segments 16 wave sparse position last size 1024 max_longest_ns 4135249
- PROBLEM linux segments 16 wave sparse position last size 64 max_longest_ns 3835669
- PROBLEM linux segments 16 wave sparse position none size 1024 max_longest_ns 3867383
- PROBLEM linux segments 16 wave sparse position none size 64 max_longest_ns 5102918
- PROBLEM linux segments 4 wave dense position first size 1024 max_longest_ns 1347742
- PROBLEM linux segments 4 wave dense position last size 1024 max_longest_ns 1553599
- PROBLEM linux segments 4 wave dense position last size 64 max_longest_ns 1829102
- PROBLEM linux segments 4 wave dense position none size 1024 max_longest_ns 1661353
- PROBLEM linux segments 4 wave dense position none size 64 max_longest_ns 1540493
- PROBLEM linux segments 4 wave sparse position last size 1024 max_longest_ns 1141835
- PROBLEM linux segments 4 wave sparse position last size 64 max_longest_ns 1153208
- PROBLEM linux segments 4 wave sparse position none size 1024 max_longest_ns 1114908
- PROBLEM linux segments 4 wave sparse position none size 64 max_longest_ns 1131541
- PROBLEM linux segments 64 wave dense position first size 1024 max_longest_ns 33094553
- PROBLEM linux segments 64 wave dense position last size 1024 max_longest_ns 33305035
- PROBLEM linux segments 64 wave dense position last size 64 max_longest_ns 33558447
- PROBLEM linux segments 64 wave dense position none size 1024 max_longest_ns 33297747
- PROBLEM linux segments 64 wave dense position none size 64 max_longest_ns 33307967
- PROBLEM linux segments 64 wave sparse position first size 1024 max_longest_ns 15190177
- PROBLEM linux segments 64 wave sparse position first size 64 max_longest_ns 15118985
- PROBLEM linux segments 64 wave sparse position last size 1024 max_longest_ns 15272404
- PROBLEM linux segments 64 wave sparse position last size 64 max_longest_ns 15320828
- PROBLEM linux segments 64 wave sparse position none size 1024 max_longest_ns 15558234
- PROBLEM linux segments 64 wave sparse position none size 64 max_longest_ns 15505429
- PROBLEM windows segments 16 wave dense position first size 1024 max_longest_ns 16465400
- PROBLEM windows segments 16 wave dense position first size 64 max_longest_ns 4355000
- PROBLEM windows segments 16 wave dense position last size 1024 max_longest_ns 20442600
- PROBLEM windows segments 16 wave dense position last size 64 max_longest_ns 18076400
- PROBLEM windows segments 16 wave dense position none size 1024 max_longest_ns 18331100
- PROBLEM windows segments 16 wave dense position none size 64 max_longest_ns 17879600
- PROBLEM windows segments 16 wave sparse position first size 1024 max_longest_ns 6269400
- PROBLEM windows segments 16 wave sparse position first size 64 max_longest_ns 6093100
- PROBLEM windows segments 16 wave sparse position last size 1024 max_longest_ns 10026100
- PROBLEM windows segments 16 wave sparse position last size 64 max_longest_ns 7320100
- PROBLEM windows segments 16 wave sparse position none size 1024 max_longest_ns 12098100
- PROBLEM windows segments 16 wave sparse position none size 64 max_longest_ns 6459500
- PROBLEM windows segments 4 wave dense position first size 1024 max_longest_ns 3534800
- PROBLEM windows segments 4 wave dense position first size 64 max_longest_ns 1341600
- PROBLEM windows segments 4 wave dense position last size 1024 max_longest_ns 4263800
- PROBLEM windows segments 4 wave dense position last size 64 max_longest_ns 4871000
- PROBLEM windows segments 4 wave dense position none size 1024 max_longest_ns 4478800
- PROBLEM windows segments 4 wave dense position none size 64 max_longest_ns 4435400
- PROBLEM windows segments 4 wave sparse position first size 1024 max_longest_ns 2596700
- PROBLEM windows segments 4 wave sparse position first size 64 max_longest_ns 2517000
- PROBLEM windows segments 4 wave sparse position last size 1024 max_longest_ns 3337800
- PROBLEM windows segments 4 wave sparse position last size 64 max_longest_ns 4344900
- PROBLEM windows segments 4 wave sparse position none size 1024 max_longest_ns 3498300
- PROBLEM windows segments 4 wave sparse position none size 64 max_longest_ns 3680200
- PROBLEM windows segments 64 wave dense position first size 1024 max_longest_ns 70577500
- PROBLEM windows segments 64 wave dense position first size 64 max_longest_ns 1796100
- PROBLEM windows segments 64 wave dense position last size 1024 max_longest_ns 71234500
- PROBLEM windows segments 64 wave dense position last size 64 max_longest_ns 72148200
- PROBLEM windows segments 64 wave dense position none size 1024 max_longest_ns 70699100
- PROBLEM windows segments 64 wave dense position none size 64 max_longest_ns 72553700
- PROBLEM windows segments 64 wave sparse position first size 1024 max_longest_ns 7989400
- PROBLEM windows segments 64 wave sparse position first size 64 max_longest_ns 7194000
- PROBLEM windows segments 64 wave sparse position last size 1024 max_longest_ns 7602000
- PROBLEM windows segments 64 wave sparse position last size 64 max_longest_ns 8683000
- PROBLEM windows segments 64 wave sparse position none size 1024 max_longest_ns 7767900
- PROBLEM windows segments 64 wave sparse position none size 64 max_longest_ns 10792000

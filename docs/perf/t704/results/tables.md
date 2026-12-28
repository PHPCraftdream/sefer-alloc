# T703 ingress sweep - derived tables

576 timed cells (2 OS x 4 clean arms x 36 scenarios x 2 touch modes); each cell pools 3 host files x 3 samples = 9 measurements. longest_ns/p99_ns/p999_ns/cycle_ns are the median of the pooled samples; max_longest_ns is the worst sample. Columns pair untouched (first) with touched (second) SIDE BY SIDE per scenario. The bounded and bounded-clean arms are descriptive for the per-arm tables; only bounded-clean feeds acceptance goals 1-2. ns.

## arm `production`

### os `linux`

| segments | wave | position | size | longest_ns untouched | longest_ns touched | max_longest_ns untouched | max_longest_ns touched | cycle_ns untouched | cycle_ns touched |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| 4 | dense | first | 64 | 313385 | 207778 | 704667 | 438976 | 7920727 | 7652628 |
| 4 | dense | first | 1024 | 595111 | 337871 | 1524071 | 916634 | 7724331 | 7383925 |
| 4 | dense | last | 64 | 899135 | 497599 | 1921943 | 985954 | 8297556 | 7991161 |
| 4 | dense | last | 1024 | 736603 | 353825 | 1565557 | 567634 | 7757524 | 7317400 |
| 4 | dense | none | 64 | 788382 | 470509 | 2141493 | 776765 | 7863640 | 7587542 |
| 4 | dense | none | 1024 | 786778 | 460374 | 1685835 | 613717 | 8039994 | 7716283 |
| 4 | sparse | first | 64 | 391381 | 64767 | 881278 | 94052 | 7075712 | 6686342 |
| 4 | sparse | first | 1024 | 388705 | 65457 | 863003 | 100507 | 7116245 | 6733034 |
| 4 | sparse | last | 64 | 530771 | 106389 | 1144079 | 168217 | 7053099 | 6647801 |
| 4 | sparse | last | 1024 | 521814 | 82272 | 1145041 | 149395 | 7088111 | 6746695 |
| 4 | sparse | none | 64 | 510523 | 98927 | 1159222 | 168056 | 6977457 | 6692184 |
| 4 | sparse | none | 1024 | 509722 | 117815 | 1145680 | 281197 | 6869731 | 6832485 |
| 16 | dense | first | 64 | 292797 | 202308 | 961488 | 327084 | 9157072 | 9326222 |
| 16 | dense | first | 1024 | 2975104 | 1708576 | 8632510 | 3501594 | 12358312 | 10472274 |
| 16 | dense | last | 64 | 3300852 | 1874536 | 7428750 | 5076770 | 12404342 | 11111385 |
| 16 | dense | last | 1024 | 3151584 | 1969844 | 8319929 | 4879773 | 11805813 | 10509851 |
| 16 | dense | none | 64 | 3242402 | 1820733 | 8057350 | 5352005 | 12083136 | 10654334 |
| 16 | dense | none | 1024 | 3253165 | 1807292 | 8643047 | 3530485 | 12753108 | 10803908 |
| 16 | sparse | first | 64 | 1743215 | 162704 | 3723965 | 230667 | 8244929 | 6935738 |
| 16 | sparse | first | 1024 | 1765015 | 166751 | 3642681 | 222248 | 8306330 | 6975623 |
| 16 | sparse | last | 64 | 1887975 | 192805 | 4106279 | 270229 | 8237577 | 6886767 |
| 16 | sparse | last | 1024 | 1903924 | 181995 | 3941927 | 251150 | 8335262 | 6968764 |
| 16 | sparse | none | 64 | 1911368 | 182801 | 3952155 | 302088 | 8215635 | 6877900 |
| 16 | sparse | none | 1024 | 1812655 | 178153 | 4040794 | 232859 | 8355041 | 7101946 |
| 64 | dense | first | 64 | 305350 | 227063 | 693588 | 557194 | 16056192 | 15996556 |
| 64 | dense | first | 1024 | 12457827 | 7214959 | 33727246 | 23895045 | 29696409 | 23414662 |
| 64 | dense | last | 64 | 12511671 | 7413268 | 34206333 | 24375719 | 31909334 | 24256354 |
| 64 | dense | last | 1024 | 12542186 | 7234624 | 34300336 | 27541350 | 29267509 | 23433257 |
| 64 | dense | none | 64 | 12703837 | 7344161 | 34075635 | 27078993 | 29950353 | 23925526 |
| 64 | dense | none | 1024 | 12669502 | 7313851 | 33919354 | 26283869 | 30027688 | 24034539 |
| 64 | sparse | first | 64 | 7205071 | 748351 | 15894828 | 1073858 | 14487666 | 7785134 |
| 64 | sparse | first | 1024 | 7406888 | 750594 | 19292457 | 1070149 | 14689583 | 7827252 |
| 64 | sparse | last | 64 | 7489411 | 772848 | 18183629 | 1136116 | 14648527 | 7794151 |
| 64 | sparse | last | 1024 | 7549374 | 779198 | 15478217 | 1129450 | 14754545 | 7920847 |
| 64 | sparse | none | 64 | 7564963 | 783455 | 15334090 | 1096367 | 14621546 | 7759146 |
| 64 | sparse | none | 1024 | 7565413 | 774710 | 15446684 | 1158826 | 14840295 | 7954931 |

### os `windows`

| segments | wave | position | size | longest_ns untouched | longest_ns touched | max_longest_ns untouched | max_longest_ns touched | cycle_ns untouched | cycle_ns touched |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| 4 | dense | first | 64 | 681700 | 205100 | 869100 | 365500 | 4996500 | 4627600 |
| 4 | dense | first | 1024 | 1840400 | 340500 | 3299400 | 354500 | 6195600 | 3923100 |
| 4 | dense | last | 64 | 2587700 | 553400 | 3089000 | 1203200 | 6852300 | 4953800 |
| 4 | dense | last | 1024 | 2564000 | 367100 | 2599600 | 1345700 | 6124200 | 3958900 |
| 4 | dense | none | 64 | 2537400 | 463600 | 5021300 | 1762000 | 6340800 | 4232400 |
| 4 | dense | none | 1024 | 2456700 | 450200 | 4520800 | 576600 | 7043100 | 4875200 |
| 4 | sparse | first | 64 | 1368000 | 70200 | 1949700 | 90900 | 4914600 | 3153300 |
| 4 | sparse | first | 1024 | 1404500 | 69200 | 1712800 | 72100 | 5437300 | 3586800 |
| 4 | sparse | last | 64 | 1703300 | 103700 | 2358400 | 122100 | 4557000 | 3120600 |
| 4 | sparse | last | 1024 | 1719500 | 93200 | 1883900 | 101500 | 5078900 | 3590900 |
| 4 | sparse | none | 64 | 1702100 | 100100 | 1832000 | 115600 | 4485400 | 3139400 |
| 4 | sparse | none | 1024 | 1694600 | 100600 | 1948000 | 135700 | 5161200 | 3826900 |
| 16 | dense | first | 64 | 655100 | 225100 | 970500 | 272800 | 7540200 | 6821200 |
| 16 | dense | first | 1024 | 8635900 | 1624600 | 11114600 | 1811900 | 15661400 | 7600400 |
| 16 | dense | last | 64 | 9763100 | 1827500 | 11606700 | 2199700 | 16765800 | 8336000 |
| 16 | dense | last | 1024 | 9579400 | 1675900 | 13975200 | 1855400 | 16034200 | 7672300 |
| 16 | dense | none | 64 | 9945600 | 1849800 | 26616000 | 1947100 | 16398000 | 7979400 |
| 16 | dense | none | 1024 | 10278900 | 1822600 | 10537800 | 1918000 | 17052900 | 8468800 |
| 16 | sparse | first | 64 | 4395400 | 206600 | 5763100 | 238800 | 7922100 | 3428800 |
| 16 | sparse | first | 1024 | 4407400 | 206200 | 7389400 | 233400 | 8617700 | 3995500 |
| 16 | sparse | last | 64 | 5478800 | 234900 | 7737100 | 265600 | 8775700 | 3421000 |
| 16 | sparse | last | 1024 | 6027700 | 218500 | 7115700 | 290700 | 9853200 | 4018100 |
| 16 | sparse | none | 64 | 6040700 | 226500 | 6656700 | 337400 | 9278200 | 3387400 |
| 16 | sparse | none | 1024 | 6147500 | 222100 | 7124300 | 253900 | 10101000 | 4036500 |
| 64 | dense | first | 64 | 612200 | 230400 | 863700 | 236500 | 16512500 | 16024100 |
| 64 | dense | first | 1024 | 35502400 | 6871100 | 44060400 | 7701500 | 49471600 | 21777500 |
| 64 | dense | last | 64 | 39733500 | 7022500 | 42506300 | 8168300 | 56033600 | 22622700 |
| 64 | dense | last | 1024 | 41086200 | 7138000 | 42354800 | 17366500 | 56105000 | 22247600 |
| 64 | dense | none | 64 | 37356200 | 7369500 | 41700300 | 7944300 | 52685200 | 22423900 |
| 64 | dense | none | 1024 | 39884400 | 7236500 | 49179100 | 9556100 | 55936200 | 23093300 |
| 64 | sparse | first | 64 | 4925700 | 868500 | 7332800 | 909800 | 8630700 | 4506700 |
| 64 | sparse | first | 1024 | 5012700 | 863700 | 5526400 | 932500 | 9418400 | 5212700 |
| 64 | sparse | last | 64 | 5518600 | 927300 | 6687500 | 1259200 | 9833100 | 4675000 |
| 64 | sparse | last | 1024 | 5436100 | 877300 | 6717300 | 957500 | 9869900 | 5105000 |
| 64 | sparse | none | 64 | 5388500 | 881400 | 11908200 | 953000 | 9131900 | 4544000 |
| 64 | sparse | none | 1024 | 4933100 | 900200 | 11780900 | 986800 | 9261300 | 5231000 |

## arm `production-fast`

### os `linux`

| segments | wave | position | size | longest_ns untouched | longest_ns touched | max_longest_ns untouched | max_longest_ns touched | cycle_ns untouched | cycle_ns touched |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| 4 | dense | first | 64 | 420948 | 304879 | 654834 | 479290 | 7778736 | 7740810 |
| 4 | dense | first | 1024 | 627652 | 389438 | 1354834 | 1017793 | 7701471 | 7463268 |
| 4 | dense | last | 64 | 992590 | 661324 | 1762012 | 917392 | 8398866 | 8141294 |
| 4 | dense | last | 1024 | 757695 | 403198 | 1636560 | 515897 | 7699288 | 7351933 |
| 4 | dense | none | 64 | 849739 | 498892 | 1727258 | 757521 | 7902320 | 7585249 |
| 4 | dense | none | 1024 | 843966 | 496597 | 1727638 | 596599 | 8058421 | 7717155 |
| 4 | sparse | first | 64 | 359722 | 60682 | 837815 | 88658 | 6948211 | 6549558 |
| 4 | sparse | first | 1024 | 370241 | 60660 | 809577 | 106880 | 7042914 | 6619588 |
| 4 | sparse | last | 64 | 472522 | 97224 | 1082412 | 117289 | 6918065 | 6579173 |
| 4 | sparse | last | 1024 | 483281 | 84729 | 1092100 | 177871 | 7049400 | 6663269 |
| 4 | sparse | none | 64 | 480457 | 95602 | 1094930 | 160924 | 6950065 | 6579031 |
| 4 | sparse | none | 1024 | 491037 | 119804 | 1087793 | 346263 | 7086819 | 6793263 |
| 16 | dense | first | 64 | 422069 | 322923 | 660062 | 465991 | 9526240 | 9496766 |
| 16 | dense | first | 1024 | 3184777 | 1935271 | 8218443 | 5492242 | 12076966 | 10648226 |
| 16 | dense | last | 64 | 3599149 | 2175511 | 8105320 | 5758521 | 12781047 | 11403416 |
| 16 | dense | last | 1024 | 3435023 | 1942684 | 8308445 | 3264467 | 12045509 | 10776335 |
| 16 | dense | none | 64 | 3518879 | 2001681 | 8441529 | 3128968 | 12261029 | 10877566 |
| 16 | dense | none | 1024 | 3470399 | 2039787 | 6627710 | 2736041 | 12275466 | 11104152 |
| 16 | sparse | first | 64 | 1780765 | 151172 | 3799147 | 198802 | 8035317 | 6860156 |
| 16 | sparse | first | 1024 | 1794670 | 160709 | 3374585 | 215038 | 8126301 | 6889713 |
| 16 | sparse | last | 64 | 2001469 | 176729 | 4188865 | 287432 | 8097255 | 6818570 |
| 16 | sparse | last | 1024 | 1983012 | 169322 | 4136544 | 231510 | 8203116 | 6916712 |
| 16 | sparse | none | 64 | 1895939 | 171380 | 3860055 | 276410 | 8015436 | 6741526 |
| 16 | sparse | none | 1024 | 1929638 | 167673 | 3996975 | 396770 | 8247709 | 7052518 |
| 64 | dense | first | 64 | 432708 | 317453 | 716743 | 593010 | 16212709 | 16177933 |
| 64 | dense | first | 1024 | 14008152 | 7888969 | 36848872 | 28938364 | 32437556 | 25458979 |
| 64 | dense | last | 64 | 14133743 | 8107829 | 37359669 | 29512978 | 33199513 | 27029465 |
| 64 | dense | last | 1024 | 13932740 | 7998823 | 37004534 | 29024442 | 32102331 | 25327062 |
| 64 | dense | none | 64 | 13845458 | 8069407 | 37192059 | 29241294 | 32367196 | 26104764 |
| 64 | dense | none | 1024 | 14089470 | 8000896 | 37184802 | 29379656 | 32541631 | 25975823 |
| 64 | sparse | first | 64 | 7137618 | 431983 | 14866671 | 674186 | 14208134 | 7311780 |
| 64 | sparse | first | 1024 | 7131995 | 443368 | 15018382 | 731599 | 14318545 | 7041913 |
| 64 | sparse | last | 64 | 7153253 | 456181 | 15013301 | 837198 | 14232548 | 7378154 |
| 64 | sparse | last | 1024 | 7250806 | 465621 | 15021825 | 703404 | 14383442 | 7507063 |
| 64 | sparse | none | 64 | 7127165 | 458560 | 16125979 | 782514 | 14061161 | 7370931 |
| 64 | sparse | none | 1024 | 7422267 | 456668 | 14940059 | 771315 | 14704862 | 7608793 |

### os `windows`

| segments | wave | position | size | longest_ns untouched | longest_ns touched | max_longest_ns untouched | max_longest_ns touched | cycle_ns untouched | cycle_ns touched |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| 4 | dense | first | 64 | 784500 | 286500 | 841600 | 321300 | 4960300 | 4654400 |
| 4 | dense | first | 1024 | 1913700 | 396200 | 1998000 | 843600 | 6051700 | 4054600 |
| 4 | dense | last | 64 | 2683000 | 654900 | 3262900 | 697500 | 6940200 | 4848800 |
| 4 | dense | last | 1024 | 2512700 | 421600 | 3265100 | 475100 | 5994400 | 3981500 |
| 4 | dense | none | 64 | 2358700 | 506800 | 3414400 | 608200 | 6211000 | 4199200 |
| 4 | dense | none | 1024 | 2379000 | 499400 | 2977600 | 549500 | 6511600 | 4512200 |
| 4 | sparse | first | 64 | 1227800 | 62300 | 1485300 | 68000 | 4631300 | 3098300 |
| 4 | sparse | first | 1024 | 1257500 | 63300 | 1466900 | 68700 | 4770700 | 3349500 |
| 4 | sparse | last | 64 | 1624900 | 93600 | 2336200 | 99600 | 4634400 | 3109000 |
| 4 | sparse | last | 1024 | 1634800 | 87800 | 2284200 | 104600 | 4727600 | 3319300 |
| 4 | sparse | none | 64 | 1620400 | 87700 | 1910400 | 96400 | 4625100 | 3097100 |
| 4 | sparse | none | 1024 | 1612100 | 87300 | 2008400 | 138700 | 4881000 | 3405700 |
| 16 | dense | first | 64 | 769100 | 297900 | 1079400 | 742000 | 7985600 | 7011300 |
| 16 | dense | first | 1024 | 8786000 | 1977300 | 11151400 | 2351900 | 15071300 | 7884300 |
| 16 | dense | last | 64 | 9601400 | 2097200 | 12632200 | 2625200 | 16298200 | 8503700 |
| 16 | dense | last | 1024 | 9518600 | 1862200 | 11319400 | 2119000 | 15414800 | 7756600 |
| 16 | dense | none | 64 | 9765200 | 1915800 | 13592800 | 2215200 | 15993700 | 7935200 |
| 16 | dense | none | 1024 | 9970500 | 2078800 | 17957900 | 2283300 | 16439700 | 8421400 |
| 16 | sparse | first | 64 | 4275700 | 150600 | 11525000 | 179500 | 7797500 | 3341400 |
| 16 | sparse | first | 1024 | 4207000 | 147000 | 5668500 | 180200 | 8060300 | 3616200 |
| 16 | sparse | last | 64 | 4562000 | 176400 | 6091300 | 198300 | 7697800 | 3286800 |
| 16 | sparse | last | 1024 | 4799500 | 158900 | 7068100 | 192100 | 8473000 | 3611700 |
| 16 | sparse | none | 64 | 5595600 | 170000 | 6279200 | 209800 | 8769500 | 3284900 |
| 16 | sparse | none | 1024 | 5578600 | 172000 | 6545500 | 193300 | 9073900 | 3646100 |
| 64 | dense | first | 64 | 766700 | 302500 | 912300 | 311100 | 16676100 | 16152600 |
| 64 | dense | first | 1024 | 30864700 | 7488100 | 32328300 | 8400600 | 47872800 | 22899700 |
| 64 | dense | last | 64 | 32675500 | 8027900 | 36260800 | 8879800 | 46884800 | 23698400 |
| 64 | dense | last | 1024 | 32646800 | 8649700 | 38318900 | 9763400 | 47973100 | 22814300 |
| 64 | dense | none | 64 | 32522900 | 7555600 | 33360400 | 8820300 | 47802800 | 22849700 |
| 64 | dense | none | 1024 | 32871100 | 7488100 | 34003300 | 8924600 | 48559300 | 23011000 |
| 64 | sparse | first | 64 | 11745200 | 547600 | 13448700 | 668200 | 15558100 | 4170900 |
| 64 | sparse | first | 1024 | 8340500 | 540400 | 12347200 | 646500 | 12028500 | 4363900 |
| 64 | sparse | last | 64 | 8964200 | 568700 | 12079400 | 604000 | 12624700 | 4168500 |
| 64 | sparse | last | 1024 | 10208700 | 559000 | 11996000 | 665700 | 14118200 | 4374000 |
| 64 | sparse | none | 64 | 11556000 | 568300 | 11932600 | 1021800 | 15301300 | 4102600 |
| 64 | sparse | none | 1024 | 11583900 | 552000 | 12134800 | 615300 | 15474700 | 4442400 |

## arm `mimalloc`

### os `linux`

| segments | wave | position | size | longest_ns untouched | longest_ns touched | max_longest_ns untouched | max_longest_ns touched | cycle_ns untouched | cycle_ns touched |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| 4 | dense | first | 64 | 4286 | 4647 | 6189 | 8509 | 8649539 | 8565063 |
| 4 | dense | first | 1024 | 2674 | 2003 | 11571 | 4158 | 7764365 | 8106633 |
| 4 | dense | last | 64 | 4313 | 5128 | 13650 | 27144 | 8647916 | 8571904 |
| 4 | dense | last | 1024 | 2073 | 1913 | 4513 | 3918 | 7661362 | 7792021 |
| 4 | dense | none | 64 | 2093 | 1907 | 15443 | 8431 | 7794350 | 7788029 |
| 4 | dense | none | 1024 | 1443 | 1883 | 6400 | 11216 | 7855259 | 7988968 |
| 4 | sparse | first | 64 | 1773 | 1873 | 13338 | 3332 | 6657502 | 6669159 |
| 4 | sparse | first | 1024 | 113551 | 111408 | 462827 | 264656 | 7053366 | 6915655 |
| 4 | sparse | last | 64 | 1823 | 1824 | 16260 | 32929 | 6686825 | 6701938 |
| 4 | sparse | last | 1024 | 127258 | 115916 | 218379 | 456826 | 6903827 | 6909757 |
| 4 | sparse | none | 64 | 1653 | 2595 | 26509 | 11973 | 6578582 | 6609142 |
| 4 | sparse | none | 1024 | 121386 | 129181 | 363554 | 457876 | 6894240 | 6906692 |
| 16 | dense | first | 64 | 6900 | 6829 | 30415 | 20383 | 13337482 | 12477421 |
| 16 | dense | first | 1024 | 4218 | 2164 | 13755 | 6645 | 11298567 | 11786595 |
| 16 | dense | last | 64 | 5629 | 4667 | 9226 | 9162 | 12478265 | 12206143 |
| 16 | dense | last | 1024 | 2194 | 2425 | 14956 | 12148 | 11518570 | 11263061 |
| 16 | dense | none | 64 | 2704 | 2563 | 4408 | 3505 | 12098978 | 11524286 |
| 16 | dense | none | 1024 | 2233 | 1824 | 11418 | 2725 | 12000487 | 11510375 |
| 16 | sparse | first | 64 | 1654 | 1643 | 14752 | 10797 | 6772787 | 6632732 |
| 16 | sparse | first | 1024 | 127866 | 121086 | 441311 | 495790 | 6952840 | 6986853 |
| 16 | sparse | last | 64 | 1420 | 1482 | 3156 | 2761 | 6670836 | 6646769 |
| 16 | sparse | last | 1024 | 111488 | 116117 | 258144 | 323719 | 6952920 | 6937881 |
| 16 | sparse | none | 64 | 1953 | 1382 | 7678 | 1963 | 6647356 | 6613356 |
| 16 | sparse | none | 1024 | 107190 | 123340 | 259036 | 372649 | 6979730 | 6953412 |
| 64 | dense | first | 64 | 5819 | 5528 | 10390 | 15621 | 28109772 | 24029832 |
| 64 | dense | first | 1024 | 11187 | 10356 | 26396 | 31917 | 26838379 | 27720723 |
| 64 | dense | last | 64 | 4666 | 5601 | 12768 | 8138 | 27653479 | 26085184 |
| 64 | dense | last | 1024 | 10876 | 11277 | 28627 | 21642 | 29647992 | 26888211 |
| 64 | dense | none | 64 | 4727 | 4166 | 14497 | 15714 | 28403617 | 27187600 |
| 64 | dense | none | 1024 | 3075 | 4276 | 14767 | 11037 | 26685172 | 26555488 |
| 64 | sparse | first | 64 | 126306 | 109644 | 223341 | 252259 | 6635258 | 6676823 |
| 64 | sparse | first | 1024 | 113191 | 121086 | 466129 | 467840 | 6772061 | 6850670 |
| 64 | sparse | last | 64 | 110255 | 107130 | 256206 | 275386 | 6567020 | 6624666 |
| 64 | sparse | last | 1024 | 109494 | 112901 | 474408 | 453873 | 6844948 | 6866382 |
| 64 | sparse | none | 64 | 1528 | 1490 | 7132 | 7865 | 6474414 | 6543725 |
| 64 | sparse | none | 1024 | 105918 | 116358 | 456773 | 400130 | 6845418 | 6813359 |

### os `windows`

| segments | wave | position | size | longest_ns untouched | longest_ns touched | max_longest_ns untouched | max_longest_ns touched | cycle_ns untouched | cycle_ns touched |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| 4 | dense | first | 64 | 4000 | 4600 | 4600 | 23200 | 4802800 | 4802300 |
| 4 | dense | first | 1024 | 1400 | 1300 | 24900 | 26700 | 3886700 | 3891400 |
| 4 | dense | last | 64 | 4000 | 4000 | 14700 | 23500 | 4855600 | 4805900 |
| 4 | dense | last | 1024 | 1100 | 1000 | 2500 | 1600 | 3872000 | 3889300 |
| 4 | dense | none | 64 | 1300 | 1400 | 17100 | 62300 | 4055000 | 4073300 |
| 4 | dense | none | 1024 | 1100 | 1000 | 23400 | 13700 | 4078200 | 4150500 |
| 4 | sparse | first | 64 | 7700 | 6900 | 63400 | 16500 | 3058500 | 3046700 |
| 4 | sparse | first | 1024 | 6800 | 10100 | 219400 | 17900 | 3438100 | 3446200 |
| 4 | sparse | last | 64 | 7300 | 7800 | 9600 | 25600 | 3033800 | 3038800 |
| 4 | sparse | last | 1024 | 14600 | 6900 | 363000 | 14600 | 3414200 | 3440800 |
| 4 | sparse | none | 64 | 7200 | 7900 | 16300 | 16000 | 3029100 | 3088700 |
| 4 | sparse | none | 1024 | 16400 | 16900 | 36800 | 237300 | 3544000 | 3581900 |
| 16 | dense | first | 64 | 4500 | 4700 | 47100 | 7900 | 8662500 | 8698300 |
| 16 | dense | first | 1024 | 1600 | 1600 | 1900 | 12400 | 7649200 | 7831500 |
| 16 | dense | last | 64 | 4200 | 4300 | 4900 | 5600 | 8651300 | 8724500 |
| 16 | dense | last | 1024 | 1600 | 1800 | 26000 | 313000 | 7684800 | 7777000 |
| 16 | dense | none | 64 | 2100 | 1400 | 35300 | 25500 | 7863200 | 7895800 |
| 16 | dense | none | 1024 | 1500 | 1600 | 22200 | 14900 | 7849700 | 7790000 |
| 16 | sparse | first | 64 | 6900 | 6300 | 26800 | 14600 | 3138000 | 3118200 |
| 16 | sparse | first | 1024 | 14100 | 11000 | 58900 | 133800 | 3680900 | 3667500 |
| 16 | sparse | last | 64 | 8200 | 7200 | 24900 | 50800 | 3159500 | 3139700 |
| 16 | sparse | last | 1024 | 11900 | 10100 | 43200 | 47500 | 3677400 | 3658700 |
| 16 | sparse | none | 64 | 8500 | 6800 | 31500 | 13700 | 3170400 | 3108100 |
| 16 | sparse | none | 1024 | 13300 | 7700 | 41300 | 10600 | 3646900 | 3629200 |
| 64 | dense | first | 64 | 4900 | 4800 | 23600 | 22400 | 23319600 | 23075100 |
| 64 | dense | first | 1024 | 8700 | 9300 | 12800 | 24900 | 21877300 | 21977000 |
| 64 | dense | last | 64 | 6200 | 4600 | 17300 | 26000 | 23100300 | 22817200 |
| 64 | dense | last | 1024 | 8500 | 9900 | 15800 | 15600 | 22099300 | 27989300 |
| 64 | dense | none | 64 | 2500 | 1700 | 35000 | 2700 | 22166800 | 22230600 |
| 64 | dense | none | 1024 | 2100 | 1600 | 8900 | 3600 | 21965900 | 22195600 |
| 64 | sparse | first | 64 | 9000 | 7800 | 46300 | 44800 | 3112400 | 3131200 |
| 64 | sparse | first | 1024 | 20400 | 11500 | 40200 | 101100 | 3619800 | 3658700 |
| 64 | sparse | last | 64 | 7700 | 8700 | 22600 | 9800 | 3096400 | 3125500 |
| 64 | sparse | last | 1024 | 10400 | 9700 | 29300 | 21500 | 3633900 | 3607000 |
| 64 | sparse | none | 64 | 8600 | 8400 | 11400 | 48500 | 3092900 | 3107900 |
| 64 | sparse | none | 1024 | 11200 | 19200 | 32600 | 761400 | 3618200 | 3692000 |

## arm `bounded-clean`

### os `linux`

| segments | wave | position | size | longest_ns untouched | longest_ns touched | max_longest_ns untouched | max_longest_ns touched | cycle_ns untouched | cycle_ns touched |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| 4 | dense | first | 64 | 294097 | 198279 | 660703 | 415013 | 7694321 | 7661679 |
| 4 | dense | first | 1024 | 224588 | 119437 | 510062 | 283607 | 7264300 | 7192520 |
| 4 | dense | last | 64 | 305599 | 188080 | 618008 | 753048 | 8225722 | 7976629 |
| 4 | dense | last | 1024 | 216823 | 124743 | 433351 | 203044 | 7654851 | 7320640 |
| 4 | dense | none | 64 | 228345 | 121640 | 461691 | 270418 | 7780268 | 7564768 |
| 4 | dense | none | 1024 | 213757 | 131294 | 428950 | 456577 | 7929961 | 7667711 |
| 4 | sparse | first | 64 | 143267 | 33850 | 325838 | 52688 | 6982802 | 6634910 |
| 4 | sparse | first | 1024 | 141964 | 25294 | 293303 | 30036 | 7066907 | 6706443 |
| 4 | sparse | last | 64 | 140532 | 32529 | 303472 | 59338 | 6996221 | 6660407 |
| 4 | sparse | last | 1024 | 132496 | 30877 | 309579 | 50748 | 7051845 | 6714147 |
| 4 | sparse | none | 64 | 152073 | 30465 | 299494 | 46307 | 7006110 | 6626925 |
| 4 | sparse | none | 1024 | 132496 | 129191 | 411092 | 479776 | 7133116 | 6790289 |
| 16 | dense | first | 64 | 316289 | 217996 | 591369 | 404421 | 9402051 | 9323660 |
| 16 | dense | first | 1024 | 205765 | 119858 | 481385 | 259652 | 8997279 | 8914542 |
| 16 | dense | last | 64 | 307473 | 191186 | 588855 | 414106 | 12348770 | 11039196 |
| 16 | dense | last | 1024 | 278339 | 130123 | 472536 | 294333 | 11541826 | 10504004 |
| 16 | dense | none | 64 | 225084 | 131555 | 558028 | 245266 | 11739961 | 10635500 |
| 16 | dense | none | 1024 | 269021 | 140652 | 755504 | 457097 | 12098479 | 10774956 |
| 16 | sparse | first | 64 | 170337 | 33369 | 262544 | 45355 | 8240032 | 6866742 |
| 16 | sparse | first | 1024 | 134650 | 20308 | 258365 | 37015 | 8260423 | 6911164 |
| 16 | sparse | last | 64 | 165328 | 23074 | 290500 | 38842 | 8192662 | 6901894 |
| 16 | sparse | last | 1024 | 142255 | 24937 | 284543 | 28310 | 8247323 | 6950097 |
| 16 | sparse | none | 64 | 133167 | 24424 | 270767 | 33483 | 8180764 | 6865900 |
| 16 | sparse | none | 1024 | 146242 | 135172 | 287456 | 288233 | 8267724 | 7056634 |
| 64 | dense | first | 64 | 299718 | 212385 | 717802 | 840236 | 16053870 | 15869245 |
| 64 | dense | first | 1024 | 191047 | 128441 | 543050 | 412932 | 15637471 | 15628155 |
| 64 | dense | last | 64 | 312031 | 202337 | 691219 | 490804 | 30403080 | 25364311 |
| 64 | dense | last | 1024 | 243433 | 131645 | 703423 | 414003 | 30436313 | 24441123 |
| 64 | dense | none | 64 | 255706 | 154157 | 584188 | 561549 | 30574530 | 24663888 |
| 64 | dense | none | 1024 | 240507 | 177534 | 568058 | 439565 | 31446501 | 24887033 |
| 64 | sparse | first | 64 | 142776 | 25287 | 289358 | 48375 | 14723685 | 7794260 |
| 64 | sparse | first | 1024 | 139229 | 23714 | 388436 | 36377 | 14829545 | 7889017 |
| 64 | sparse | last | 64 | 145070 | 31006 | 285620 | 37980 | 14955056 | 7769274 |
| 64 | sparse | last | 1024 | 141534 | 29716 | 281279 | 48602 | 14726544 | 7886733 |
| 64 | sparse | none | 64 | 153035 | 31098 | 324958 | 31779 | 14823802 | 7855953 |
| 64 | sparse | none | 1024 | 154497 | 142255 | 468549 | 491556 | 15113796 | 7980999 |

### os `windows`

| segments | wave | position | size | longest_ns untouched | longest_ns touched | max_longest_ns untouched | max_longest_ns touched | cycle_ns untouched | cycle_ns touched |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| 4 | dense | first | 64 | 618500 | 188700 | 659700 | 254600 | 4834000 | 4429200 |
| 4 | dense | first | 1024 | 578900 | 114400 | 630100 | 143600 | 4702600 | 3760300 |
| 4 | dense | last | 64 | 609200 | 212800 | 658300 | 227900 | 6505000 | 4851200 |
| 4 | dense | last | 1024 | 595100 | 119100 | 608400 | 127300 | 5794900 | 4003400 |
| 4 | dense | none | 64 | 592500 | 119800 | 1176000 | 136700 | 6040100 | 4323000 |
| 4 | dense | none | 1024 | 595300 | 118000 | 611100 | 174400 | 6681500 | 4880400 |
| 4 | sparse | first | 64 | 431700 | 30600 | 519900 | 47900 | 4616300 | 3147800 |
| 4 | sparse | first | 1024 | 428400 | 27000 | 463000 | 28000 | 5049300 | 3606900 |
| 4 | sparse | last | 64 | 389700 | 29100 | 474600 | 43300 | 4504600 | 3178900 |
| 4 | sparse | last | 1024 | 421100 | 28000 | 460400 | 28900 | 4898400 | 3633900 |
| 4 | sparse | none | 64 | 406900 | 29900 | 481300 | 35400 | 4507000 | 3143000 |
| 4 | sparse | none | 1024 | 430900 | 28000 | 834900 | 41500 | 5201100 | 3793000 |
| 16 | dense | first | 64 | 644600 | 221100 | 709200 | 246800 | 7223000 | 6686000 |
| 16 | dense | first | 1024 | 578300 | 119600 | 652700 | 154700 | 7193400 | 6085100 |
| 16 | dense | last | 64 | 642200 | 223600 | 814500 | 255300 | 16423400 | 8467500 |
| 16 | dense | last | 1024 | 675300 | 131400 | 795300 | 141700 | 15881600 | 7571300 |
| 16 | dense | none | 64 | 646200 | 137800 | 686600 | 156800 | 15800100 | 7918200 |
| 16 | dense | none | 1024 | 646100 | 130900 | 687100 | 140000 | 16633400 | 8636500 |
| 16 | sparse | first | 64 | 363400 | 37500 | 522500 | 43100 | 7928300 | 3426200 |
| 16 | sparse | first | 1024 | 343300 | 17700 | 479200 | 20900 | 8375200 | 3996300 |
| 16 | sparse | last | 64 | 398800 | 24800 | 599100 | 30100 | 7922500 | 3399800 |
| 16 | sparse | last | 1024 | 482800 | 21700 | 544100 | 25400 | 8595900 | 4027500 |
| 16 | sparse | none | 64 | 471900 | 19100 | 682600 | 25200 | 8001300 | 3383300 |
| 16 | sparse | none | 1024 | 618600 | 20400 | 658300 | 29600 | 9986500 | 4084300 |
| 64 | dense | first | 64 | 695700 | 237100 | 762400 | 329400 | 16336100 | 15871100 |
| 64 | dense | first | 1024 | 609000 | 122300 | 704100 | 146000 | 16318800 | 15130600 |
| 64 | dense | last | 64 | 732100 | 212500 | 929400 | 423100 | 55484900 | 22408500 |
| 64 | dense | last | 1024 | 685400 | 148100 | 1020900 | 223300 | 55190900 | 22147700 |
| 64 | dense | none | 64 | 678400 | 142000 | 773200 | 249800 | 55383600 | 21913300 |
| 64 | dense | none | 1024 | 643200 | 160000 | 725800 | 201800 | 50188400 | 22951500 |
| 64 | sparse | first | 64 | 123500 | 22400 | 181800 | 43400 | 8815300 | 4508800 |
| 64 | sparse | first | 1024 | 130400 | 34700 | 188600 | 51300 | 9462500 | 5224000 |
| 64 | sparse | last | 64 | 138100 | 23700 | 197800 | 108900 | 8930300 | 4505900 |
| 64 | sparse | last | 1024 | 140500 | 23500 | 229800 | 50200 | 9708900 | 5112800 |
| 64 | sparse | none | 64 | 191200 | 22100 | 218900 | 51800 | 9043800 | 4526600 |
| 64 | sparse | none | 1024 | 166500 | 24600 | 227600 | 45600 | 9581600 | 5237600 |

## T704 acceptance (fresh verdict for THIS run's data)

verdict: FAIL

No T703 verdict carries over: the T703 PROBLEM check is REPLACED by these goals (docs/perf/T704_PREREG.md section 6). Missing backlog measurements are INCONCLUSIVE, not rejected; the CSV is accepted either way. Backlog checks are restricted to none/last positions.

goal 1 per host: worst bounded-clean longest_ns over none/last <= 1000000 ns: 2 breach(es)
- BREACH windows host 1 worst none/last bounded-clean longest_ns 1020900 > 1000000
- BREACH windows host 3 worst none/last bounded-clean longest_ns 1176000 > 1000000
goal 2 per host, same cell: worst64 <= 1.5 x worst4 (bounded-clean, none/last): 12 breach(es)
- BREACH linux host 1 wave sparse position none size 1024 touched untouched: worst64 206419 > 1.5 x worst4 118056
- BREACH linux host 3 wave dense position none size 64 touched touched: worst64 561549 > 1.5 x worst4 270418
- BREACH linux host 3 wave dense position last size 1024 touched untouched: worst64 703423 > 1.5 x worst4 433351
- BREACH linux host 3 wave dense position last size 1024 touched touched: worst64 414003 > 1.5 x worst4 203044
- BREACH windows host 1 wave dense position none size 64 touched touched: worst64 249800 > 1.5 x worst4 121300
- BREACH windows host 1 wave dense position last size 64 touched touched: worst64 423100 > 1.5 x worst4 227900
- BREACH windows host 1 wave dense position last size 1024 touched untouched: worst64 1020900 > 1.5 x worst4 608400
- BREACH windows host 1 wave dense position last size 1024 touched touched: worst64 223300 > 1.5 x worst4 122200
- BREACH windows host 1 wave sparse position none size 64 touched touched: worst64 51800 > 1.5 x worst4 31200
- BREACH windows host 2 wave dense position none size 1024 touched touched: worst64 179000 > 1.5 x worst4 118000
- BREACH windows host 2 wave sparse position last size 1024 touched touched: worst64 50200 > 1.5 x worst4 28900
- BREACH windows host 3 wave sparse position last size 64 touched touched: worst64 108900 > 1.5 x worst4 43300
goal 3 none/last only, per host AND segments: median bounded total_empty_ns <= 1.05 x median diagnostic (all 3 samples required): 77 breach(es), 288 cell(s) checked, 0 INCONCLUSIVE (missing)
- BREACH linux host 1 segments 4 wave dense position none size 1024 touched touched: bounded=430310 diagnostic=388518
- BREACH linux host 1 segments 4 wave dense position last size 64 touched touched: bounded=505001 diagnostic=463621
- BREACH linux host 1 segments 4 wave dense position last size 1024 touched touched: bounded=347224 diagnostic=293076
- BREACH linux host 1 segments 4 wave sparse position none size 64 touched touched: bounded=108952 diagnostic=101560
- BREACH linux host 1 segments 4 wave sparse position last size 1024 touched touched: bounded=79507 diagnostic=69303
- BREACH linux host 1 segments 16 wave sparse position last size 1024 touched touched: bounded=183177 diagnostic=172257
- BREACH linux host 1 segments 64 wave sparse position none size 64 touched touched: bounded=818610 diagnostic=756306
- BREACH linux host 1 segments 64 wave sparse position last size 64 touched touched: bounded=800427 diagnostic=758300
- BREACH linux host 1 segments 64 wave sparse position last size 1024 touched untouched: bounded=6114874 diagnostic=5750378
- BREACH linux host 2 segments 4 wave dense position none size 64 touched untouched: bounded=818251 diagnostic=765506
- BREACH linux host 2 segments 4 wave sparse position none size 64 touched touched: bounded=99408 diagnostic=93945
- BREACH linux host 2 segments 4 wave sparse position last size 64 touched touched: bounded=107413 diagnostic=99976
- BREACH linux host 2 segments 16 wave sparse position none size 64 touched touched: bounded=175297 diagnostic=165609
- BREACH linux host 2 segments 16 wave sparse position none size 1024 touched touched: bounded=183588 diagnostic=163003
- BREACH linux host 2 segments 16 wave sparse position last size 64 touched untouched: bounded=2009398 diagnostic=1888255
- BREACH linux host 2 segments 16 wave sparse position last size 64 touched touched: bounded=211326 diagnostic=172150
- BREACH linux host 2 segments 64 wave sparse position none size 64 touched touched: bounded=790396 diagnostic=744396
- BREACH linux host 2 segments 64 wave sparse position last size 64 touched touched: bounded=788508 diagnostic=741000
- BREACH linux host 2 segments 64 wave sparse position last size 1024 touched touched: bounded=789010 diagnostic=736271
- BREACH linux host 3 segments 4 wave sparse position none size 64 touched touched: bounded=158265 diagnostic=94360
- BREACH linux host 3 segments 4 wave sparse position none size 1024 touched touched: bounded=156440 diagnostic=99340
- BREACH linux host 3 segments 4 wave sparse position last size 64 touched touched: bounded=163899 diagnostic=109415
- BREACH linux host 3 segments 4 wave sparse position last size 1024 touched touched: bounded=143914 diagnostic=82517
- BREACH linux host 3 segments 16 wave dense position none size 1024 touched untouched: bounded=6067691 diagnostic=5512389
- BREACH linux host 3 segments 16 wave dense position none size 1024 touched touched: bounded=4102266 diagnostic=3370184
- BREACH linux host 3 segments 16 wave dense position last size 64 touched untouched: bounded=7659012 diagnostic=5859280
- BREACH linux host 3 segments 16 wave dense position last size 64 touched touched: bounded=3894888 diagnostic=3367432
- BREACH linux host 3 segments 16 wave dense position last size 1024 touched touched: bounded=3158066 diagnostic=2891114
- BREACH linux host 3 segments 16 wave sparse position none size 64 touched touched: bounded=281233 diagnostic=254019
- BREACH linux host 3 segments 16 wave sparse position none size 1024 touched touched: bounded=253045 diagnostic=220595
- BREACH linux host 3 segments 16 wave sparse position last size 64 touched untouched: bounded=3920728 diagnostic=3445595
- BREACH linux host 3 segments 16 wave sparse position last size 64 touched touched: bounded=279519 diagnostic=262299
- BREACH linux host 3 segments 64 wave sparse position none size 64 touched touched: bounded=904358 diagnostic=831264
- BREACH linux host 3 segments 64 wave sparse position none size 1024 touched touched: bounded=903555 diagnostic=848444
- BREACH linux host 3 segments 64 wave sparse position last size 1024 touched touched: bounded=921673 diagnostic=794642
- BREACH windows host 1 segments 4 wave dense position none size 64 touched untouched: bounded=2664100 diagnostic=2314200
- BREACH windows host 1 segments 4 wave dense position none size 1024 touched untouched: bounded=2589900 diagnostic=2275300
- BREACH windows host 1 segments 4 wave dense position last size 64 touched untouched: bounded=2666500 diagnostic=2320500
- BREACH windows host 1 segments 4 wave dense position last size 1024 touched untouched: bounded=2588400 diagnostic=2342800
- BREACH windows host 1 segments 4 wave sparse position none size 64 touched untouched: bounded=1837200 diagnostic=1612100
- BREACH windows host 1 segments 4 wave sparse position none size 64 touched touched: bounded=104600 diagnostic=93600
- BREACH windows host 1 segments 4 wave sparse position none size 1024 touched untouched: bounded=1838200 diagnostic=1675600
- BREACH windows host 1 segments 4 wave sparse position last size 64 touched untouched: bounded=1882900 diagnostic=1644800
- BREACH windows host 1 segments 4 wave sparse position last size 64 touched touched: bounded=107300 diagnostic=101600
- BREACH windows host 1 segments 4 wave sparse position last size 1024 touched untouched: bounded=1863100 diagnostic=1591600
- BREACH windows host 1 segments 16 wave dense position last size 64 touched untouched: bounded=10607800 diagnostic=10013000
- BREACH windows host 1 segments 16 wave sparse position none size 1024 touched untouched: bounded=5359400 diagnostic=4857600
- BREACH windows host 1 segments 16 wave sparse position last size 1024 touched touched: bounded=202300 diagnostic=187100
- BREACH windows host 1 segments 64 wave dense position none size 64 touched untouched: bounded=40704400 diagnostic=35787800
- BREACH windows host 1 segments 64 wave dense position last size 1024 touched untouched: bounded=43819700 diagnostic=41402000
- BREACH windows host 1 segments 64 wave sparse position none size 1024 touched touched: bounded=934600 diagnostic=875400
- BREACH windows host 1 segments 64 wave sparse position last size 64 touched touched: bounded=895000 diagnostic=828200
- BREACH windows host 1 segments 64 wave sparse position last size 1024 touched untouched: bounded=5256900 diagnostic=4896800
- BREACH windows host 1 segments 64 wave sparse position last size 1024 touched touched: bounded=935100 diagnostic=881000
- BREACH windows host 2 segments 4 wave dense position none size 64 touched untouched: bounded=2565100 diagnostic=2262900
- BREACH windows host 2 segments 4 wave dense position none size 1024 touched untouched: bounded=2626600 diagnostic=2276500
- BREACH windows host 2 segments 4 wave dense position last size 64 touched untouched: bounded=2640200 diagnostic=2301600
- BREACH windows host 2 segments 4 wave dense position last size 1024 touched untouched: bounded=2556700 diagnostic=2201200
- BREACH windows host 2 segments 4 wave sparse position none size 64 touched untouched: bounded=1843400 diagnostic=1701300
- BREACH windows host 2 segments 4 wave sparse position none size 1024 touched untouched: bounded=1855500 diagnostic=1704500
- BREACH windows host 2 segments 4 wave sparse position last size 64 touched untouched: bounded=1865100 diagnostic=1621200
- BREACH windows host 2 segments 4 wave sparse position last size 1024 touched untouched: bounded=1859000 diagnostic=1641200
- BREACH windows host 2 segments 16 wave sparse position none size 64 touched untouched: bounded=5067600 diagnostic=4752400
- BREACH windows host 2 segments 16 wave sparse position none size 64 touched touched: bounded=218300 diagnostic=191200
- BREACH windows host 2 segments 16 wave sparse position none size 1024 touched untouched: bounded=6085600 diagnostic=4663100
- BREACH windows host 2 segments 64 wave dense position none size 64 touched touched: bounded=7318200 diagnostic=6951300
- BREACH windows host 2 segments 64 wave dense position last size 1024 touched touched: bounded=7245200 diagnostic=6765800
- BREACH windows host 2 segments 64 wave sparse position none size 64 touched touched: bounded=907600 diagnostic=843300
- BREACH windows host 2 segments 64 wave sparse position none size 1024 touched untouched: bounded=6389200 diagnostic=4873800
- BREACH windows host 2 segments 64 wave sparse position last size 1024 touched untouched: bounded=5121700 diagnostic=4875200
- BREACH windows host 2 segments 64 wave sparse position last size 1024 touched touched: bounded=855800 diagnostic=807400
- BREACH windows host 3 segments 4 wave dense position none size 64 touched untouched: bounded=2309600 diagnostic=2169400
- BREACH windows host 3 segments 4 wave dense position last size 64 touched untouched: bounded=2348000 diagnostic=2190800
- BREACH windows host 3 segments 4 wave dense position last size 1024 touched touched: bounded=438700 diagnostic=401800
- BREACH windows host 3 segments 4 wave sparse position none size 1024 touched touched: bounded=89200 diagnostic=83900
- BREACH windows host 3 segments 4 wave sparse position last size 64 touched untouched: bounded=1674200 diagnostic=1573600
- BREACH windows host 3 segments 64 wave sparse position last size 64 touched touched: bounded=801300 diagnostic=760600
goal 4 none/last only, per host AND segments: WORST bounded extra_reserved - worst diagnostic <= 1 (all 3 samples required): 0 breach(es), 288 cell(s) checked, 0 INCONCLUSIVE (missing)

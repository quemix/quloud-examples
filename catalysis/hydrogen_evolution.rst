==========================================
吸着が強い金属ほど、よい触媒なのか
==========================================

水を電気分解すると、陰極では水素イオンが電子を受け取り、水素ガスが発生します（水素発生反応）。
この反応では、まず電極の表面に水素原子 H が吸着します。そのあと、吸着した H に別の水素イオンと電子が加わるか、吸着した H どうしが結びついて、H₂ として表面を離れます。
陰極に白金を使うと、ほかの多くの金属より小さな電圧で反応が進みます。
H を強くつかまえる金属ほど、よく効くのでしょうか。それとも、つかまえた H を手放せなくなるのでしょうか。

この記事では、Pt、Pd、Ni、Rh、Ir、Cu、Au、Ag の8種の金属で、原子が最も密に並んだ (111) 面に H を1個置き、吸着の強さを第一原理計算で求めます。
吸着エネルギーを、反応の起こりやすさを議論できる自由エネルギーに直すまでの補正も、振動の計算で一つずつ確かめます。

.. _her-model:

表面のモデルと計算条件
======================

各金属のバルク（結晶内部）の格子定数を求め、そこから4層の薄い板（スラブ）を切り出します。
板は面内に2×2の大きさで、1層に4原子が並びます。その片面に H を1個置くので、表面の原子4個あたり H が1個（被覆率1/4）です。
周期的に並ぶ板の間には15 Åの真空を置き、下の2層を結晶内部の位置に固定して、上の2層と H の位置を緩和します。

H を置く場所の候補は、 :numref:`fig-her-sites` の3つです。
表面の原子1個の真上が top、表面の原子3個に囲まれたくぼみのうち、真下の第2層に原子があるものが hcp、真下に第2層の原子がなく第3層の原子があるものが fcc です。
fcc と hcp の呼び名は、その位置に次の層の原子を積むと、それぞれ面心立方（fcc）と六方最密（hcp）の積み方になることから来ています。

.. figure:: figures/pt111_sites.png
   :name: fig-her-sites
   :align: center
   :width: 60%
   :alt: Pt(111) のスラブを上から見た図。最表面、第2層、第3層の原子を濃い灰色から薄い灰色で描き、fcc、hcp、top の各サイトに置いた H の緩和後の位置を色と形で示す。

   Pt(111) の2×2のスラブを上から見た図。灰色の円は上から3層の Pt 原子で、平行四辺形が計算に使ったセル。色の付いた印は、H を fcc、hcp、top に置いた3つの別々の計算で緩和したあとの H の位置を1枚に重ねたもの。hcp の H の真下には第2層の原子、fcc の H の真下には第3層の原子がある。

計算条件を :numref:`tab-her-conditions` にまとめます。
密度汎関数理論の計算には Quantum ESPRESSO 7.5 [1]_ [2]_ を使い、交換相関汎関数は PBE [3]_ です。
H₂ 分子は、エネルギーの基準にするため、スラブと同じ条件で大きな立方体の箱に1個だけ置いて計算します。

.. list-table:: 計算条件。すべての計算でQuantum ESPRESSO 7.5、PBE、PAW擬ポテンシャル（PSlibrary 1.0.0 [4]_ ）、波動関数のカットオフ70 Ry、電荷密度のカットオフ700 Ry、Marzari–Vanderbiltのスメアリング [5]_ （幅0.02 Ry）を使用。
   :name: tab-her-conditions
   :class: wrap-table
   :align: center
   :header-rows: 1
   :widths: 18 82

   * - 対象
     - 条件
   * - バルク
     - 1原子のfcc原始胞。k点16×16×16。格子を緩和（残る圧力0.1 kbar以下）。Niだけ磁性を考える（スピン分極、Niの初期スピン0.5）。
   * - スラブ
     - 面は (111)、大きさは2×2、4層、真空15 Å。バルクで求めた格子定数から切り出す。k点8×8×1。下2層を固定し、力の各成分が0.01 eV/Å以下になるまで緩和。
   * - H
     - スラブの片面に1個（被覆率1/4）。fcc、hcp、topの3サイトで別々に緩和。
   * - H₂
     - 一辺15.9 Å（30 bohr）の立方体の箱に1分子。k点はΓ点のみ。
   * - 振動
     - 最も安定なサイトに置いたHと、H₂の振動数を密度汎関数摂動論 [6]_ でΓ点について計算。スラブではHだけを動かし、金属原子は止める。

バルクの格子定数を、零点振動による膨張を除いた実験値 [7]_ と比べたのが :numref:`tab-her-lattice` です。
8種とも実験値より0.3〜2.5%大きく、PBE で格子定数がやや長く出る、よく知られた傾向どおりです。
同じ文献には、同じ PBE を擬ポテンシャルを使わない全電子法で解いた値も載っています。今回の値との差は0.017 Å以内で、擬ポテンシャルとカットオフの選び方による誤差は小さいことが分かります。

.. list-table:: fccの格子定数（Å）。実験値はHaasらが集めた値 [8]_ から零点振動による膨張を差し引いたもの、全電子法のPBEは同じ文献 [7]_ のTable IIIの値。差は計算値と実験値の差の実験値に対する割合。
   :name: tab-her-lattice
   :align: center
   :header-rows: 1
   :widths: 16 21 21 21 21

   * - 金属
     - 計算
     - 実験
     - 差
     - 全電子法のPBE
   * - Ni
     - 3.521
     - 3.509
     - +0.3%
     - 3.517
   * - Rh
     - 3.827
     - 3.793
     - +0.9%
     - 3.827
   * - Cu
     - 3.629
     - 3.595
     - +1.0%
     - 3.630
   * - Ir
     - 3.872
     - 3.832
     - +1.0%
     - 3.872
   * - Pt
     - 3.975
     - 3.913
     - +1.6%
     - 3.971
   * - Pd
     - 3.949
     - 3.876
     - +1.9%
     - 3.932
   * - Ag
     - 4.153
     - 4.063
     - +2.2%
     - 4.150
   * - Au
     - 4.163
     - 4.061
     - +2.5%
     - 4.147

.. _her-adsorption-energy:

吸着エネルギー
==============

H がどれだけ強く表面につかまるかを、気体の H₂ を基準にした吸着エネルギー :math:`\Delta E_\mathrm{H}` で表します（式 :eq:`her-de`）。

.. math::
   :label: her-de

   \Delta E_\mathrm{H} = E(\text{スラブ}+\mathrm{H}) - E(\text{スラブ}) - \frac{1}{2} E(\mathrm{H_2})

右辺の3つの項は、それぞれ H を置いて緩和したスラブ、H のない清浄なスラブ、H₂ 分子の全エネルギーです。
:math:`\Delta E_\mathrm{H}` が負なら、H₂ の半分を気体のまま残すより、H として表面につかまった方がエネルギーが低くなります。
基準の取り方と被覆率による違いは、技術ノートの\ `吸着エネルギーと被覆率 <https://technical-notes.quemix.com/electronic/adsorption_energy.html#adsorption-energy-definition>`__\ にまとめています。

:numref:`fig-her-de` は、8種の金属の3つのサイトで求めた :math:`\Delta E_\mathrm{H}` です。
緩和のあとも、24件すべてで H は置いたサイトにとどまりました。

.. figure:: figures/delta_e_h_sites.png
   :name: fig-her-de
   :align: center
   :width: 85%
   :alt: 8種の金属の (111) 面で、fcc、hcp、top の各サイトに置いた H の吸着エネルギー。左から Pd、Rh、Ni、Pt、Ir、Cu、Au、Ag の順で吸着が弱くなり、Au と Ag では正になる。

   各金属の (111) 面の3サイトでの :math:`\Delta E_\mathrm{H}` （式 :eq:`her-de` ）。金属は、最も安定なサイトの :math:`\Delta E_\mathrm{H}` が低い順に左から配置。0 の横線は H₂ と同じエネルギー。

:numref:`fig-her-de` から、次のことが読み取れます。

* Ir を除く7種では fcc が最も安定です。fcc と hcp の差は、8種とも0.01〜0.05 eV と小さくなっています。
* top は、Pd、Ni、Rh、Cu、Au、Ag で fcc より0.27〜0.63 eV 高くなります。Pt では fcc との差が0.04 eV しかなく、Ir では top が fcc より0.02 eV 低く、最も安定です。
* 最も安定なサイトの :math:`\Delta E_\mathrm{H}` は、Pd（−0.573 eV）、Rh、Ni が最も低く、Pt（−0.471 eV）、Ir、Cu（−0.232 eV）の順に高くなります。Au と Ag では正で、H は H₂ でいる方が安定です。

H の吸着の強さは、金属によって0.7 eV 以上も違います。
では、この強さと反応のしやすさはどう結びつくのでしょうか。
その前に、 :math:`\Delta E_\mathrm{H}` を、室温での反応を議論できる自由エネルギーに直します。

.. _her-free-energy:

吸着自由エネルギー
==================

式 :eq:`her-de` は、原子が止まっているとした全エネルギーの差です。
室温で H₂ のガスと表面の H のどちらが安定かを比べるには、原子の振動と気体の乱雑さ（エントロピー）を含めた自由エネルギーの差、吸着自由エネルギー :math:`\Delta G_\mathrm{H}` を使います（式 :eq:`her-dg`）。

.. math::
   :label: her-dg

   \Delta G_\mathrm{H} = \Delta E_\mathrm{H} + \Delta E_\mathrm{ZPE} - T \Delta S

:math:`\Delta E_\mathrm{ZPE}` は零点振動のエネルギーの差です。
量子力学では、振動数 :math:`\tilde{\nu}` （波数）の振動子は最低の状態でも :math:`\frac{1}{2} hc\tilde{\nu}` のエネルギーを持ちます。
吸着した H の3つの振動の零点エネルギーの和から、H₂ の伸縮振動の零点エネルギーの半分を引いたものが :math:`\Delta E_\mathrm{ZPE}` です（式 :eq:`her-dzpe`）。

.. math::
   :label: her-dzpe

   \Delta E_\mathrm{ZPE} = \sum_{i=1}^{3} \frac{1}{2} hc\tilde{\nu}_i - \frac{1}{2} \cdot \frac{1}{2} hc\tilde{\nu}_{\mathrm{H_2}}

振動数は、密度汎関数摂動論で原子間の力の定数を求めて計算します。
金属原子は H の63〜195倍重いので、H が振動する間、金属原子はほとんど動きません。そこで、金属原子を止めて H だけを動かした振動を求めます。
この近似が成り立つかは、あとで Pt で確かめます。
調和振動の振動数の意味と、実測の振動数との違いは、技術ノートの\ `調和振動数と実測の基本振動数 <https://technical-notes.quemix.com/electronic/harmonic_frequencies.html#harmonic-vs-anharmonic>`__\ にまとめています。

:math:`-T\Delta S` は、エントロピーの変化による項です。
気体の H₂ は空間を自由に飛び回るので、表面に固定された H よりはるかにエントロピーが大きく、吸着すると H₂ の半分のエントロピーが失われます。
吸着した H のエントロピーは小さいとして無視すると、 :math:`-T\Delta S = \frac{1}{2} T S^\circ(\mathrm{H_2})` です。
H₂ の標準エントロピー :math:`S^\circ(\mathrm{H_2}) = 130.680` J K⁻¹ mol⁻¹（298.15 K、1 bar） [9]_ から、298.15 K で :math:`-T\Delta S = +0.202` eV になります。

最も安定なサイトで求めた H の振動数と、式 :eq:`her-dg` の各項を :numref:`tab-her-dg` に示します。
H₂ の伸縮振動は4312.5 cm⁻¹ で、 :math:`\frac{1}{2}` の零点エネルギーは0.134 eV です。この値は、H₂ の分光測定から求めた調和振動数4401.2 cm⁻¹ [10]_ より2.0%小さくなっています。

.. list-table:: 最も安定なサイトでのHの振動数と、式 :eq:`her-dg` の各項（eV）。−TΔSは全金属で +0.202 eV。値は小数3桁に丸めた表示値で、和は丸めの分だけずれる場合あり。
   :name: tab-her-dg
   :align: center
   :header-rows: 1
   :widths: 14 10 28 16 16 16

   * - 金属
     - サイト
     - Hの振動数（cm⁻¹）
     - ΔE\ :sub:`H`
     - ΔE\ :sub:`ZPE`
     - ΔG\ :sub:`H`
   * - Pd
     - fcc
     - 839、839、973
     - −0.573
     - +0.031
     - −0.340
   * - Rh
     - fcc
     - 773、773、1098
     - −0.569
     - +0.030
     - −0.337
   * - Ni
     - fcc
     - 877、878、1137
     - −0.557
     - +0.046
     - −0.310
   * - Pt
     - fcc
     - 661、661、1050
     - −0.471
     - +0.013
     - −0.256
   * - Ir
     - top
     - 408、408、2141
     - −0.419
     - +0.050
     - −0.167
   * - Cu
     - fcc
     - 873、873、1042
     - −0.232
     - +0.039
     - +0.009
   * - Au
     - fcc
     - 718、718、826
     - +0.133
     - +0.007
     - +0.341
   * - Ag
     - fcc
     - 765、772、802
     - +0.166
     - +0.011
     - +0.380

:numref:`tab-her-dg` から、次のことが読み取れます。

* くぼみのサイト（fcc）の H は、面に平行な2つの振動（2つの値が等しい、または近い）と、面に垂直な1つの振動を持ちます。垂直な振動は802〜1137 cm⁻¹ です。
* Ir の top の H は、真下の Ir 原子1個とだけ結合するので、垂直な振動が2141 cm⁻¹ と高く、平行な振動は408 cm⁻¹ と低くなります。
* :math:`\Delta E_\mathrm{ZPE}` は +0.007〜+0.050 eV で、 :math:`-T\Delta S` の +0.202 eV よりずっと小さい値です。2つを合わせた補正は +0.21〜+0.25 eV の範囲にあります。
* 補正がどの金属でもほぼ同じなので、 :math:`\Delta G_\mathrm{H}` の金属による違いは、 :math:`\Delta E_\mathrm{H}` の違いでほとんど決まります。 :math:`\Delta G_\mathrm{H}` が0に最も近いのは Cu（+0.009 eV）で、Pt は −0.256 eV です。

金属原子を止める近似を確かめるため、Pt の fcc では、スラブの全17原子を動かした振動も計算しました。
金属原子の振動は179 cm⁻¹ 以下で、H の振動とははっきり分かれています。
金属原子も一緒に動くとした H の振動数は662.6、662.6、1053.4 cm⁻¹ で、 :math:`\Delta E_\mathrm{ZPE}` は +0.0138 eV でした。H だけを動かした値（+0.0134 eV）との差は0.0004 eV です。

.. _her-volcano:

交換電流との比較
================

水素発生反応の触媒としての効きは、交換電流密度 :math:`i_0` で比べます。
:math:`i_0` は、反応が平衡にある電位で、H₂ ができる向きとその逆向きにそれぞれ流れている電流の大きさ（電極の面積あたり）です。
:math:`i_0` が大きい金属ほど、平衡から電位を少しずらすだけで大きな電流が流れるので、よい触媒です。

Nørskov ら [11]_ は、文献で測定された :math:`i_0` を集め、密度汎関数理論で計算した :math:`\Delta G_\mathrm{H}` に対して並べると、山の形（火山型）になることを示しました。
:numref:`fig-her-volcano` は、同じ論文の表にある測定値を、論文の計算値（左）と今回の計算値（右）に対して並べたものです。

.. figure:: figures/volcano.png
   :name: fig-her-volcano
   :alt: 測定された交換電流密度の対数を、左は Nørskov らの計算した ΔG_H、右は今回の ΔG_H に対して並べた2枚の図。どちらも Pt、Pd、Rh、Ir が上に集まり、Cu、Au、Ag が右下に並ぶ。右の図では全体が左に約0.15 eV ずれている。
   :width: 95%
   :align: center

   測定された交換電流密度 :math:`i_0` と :math:`\Delta G_\mathrm{H}` の関係。 :math:`i_0` は Nørskov ら [11]_ の Table I に集められた測定値で、同じ金属に複数の測定があるときはすべて表示。塗りつぶしは多結晶、白抜きは (111) 単結晶の測定。左の :math:`\Delta G_\mathrm{H}` は同じ論文の RPBE の計算値（ :math:`\Delta E_\mathrm{H}` ＋0.24 eV）、右は今回の PBE の値（ :numref:`tab-her-dg` 。Ir は top、ほかは fcc）。縦の線は :math:`\Delta G_\mathrm{H} = 0`。

:numref:`fig-her-volcano` から、次のことが読み取れます。

* 左（論文の値）では、 :math:`i_0` が大きい Pt、Pd、Rh、Ir が :math:`\Delta G_\mathrm{H}` = −0.14〜+0.03 eV に集まっています。H を強くつかむ Ni（−0.27 eV）と、つかむ力の弱い Cu、Au、Ag（+0.19〜+0.51 eV）では、 :math:`i_0` が1桁半から5桁小さくなります。
* 右（今回の値）でも、金属の並び方はほぼ同じで、山の形が見えます。ただし全体が左に約0.15 eV ずれ、山の頂上は −0.34〜−0.17 eV に来ます。 :math:`\Delta G_\mathrm{H}` が0に最も近い Cu は、 :math:`i_0` が Pt より2桁以上小さい金属です。
* 同じ金属でも、測定によって :math:`i_0` が1桁以上違うことがあります（Ag は −5.0 と −7.85）。

* 右の図では、Ni（−0.31 eV）が Pd、Rh（−0.34 eV）と同じ位置に来ます。左の図では Ni は Pd より0.13 eV 左にあり、 :math:`i_0` が小さいことと合っています。

H を強くつかむ金属では、表面が H で埋まって空いた場所が少なくなり、H どうしが結びついて H₂ として離れる段階が遅くなります。
H をつかむ力が弱い金属では、H が表面につく最初の段階が上り坂になり、遅くなります。
:math:`\Delta G_\mathrm{H}` が0に近い金属では、どちらの段階も大きな上り坂になりません。
吸着が強い金属ほどよい触媒なのではなく、強すぎも弱すぎもしない金属がよい触媒です [11]_。

山の頂上の位置が左右の図で違うのは、計算の条件が違うためです。
Nørskov らの計算と今回の計算では、交換相関汎関数（論文は RPBE [12]_、今回は PBE）、スラブの層の数（3層と4層）、緩和する層（最上層だけと上の2層）、スピン分極の有無などが違います。
そこで、汎関数だけを RPBE に替え、ほかの条件は今回と同じにして、Pt、Cu、Ni を計算し直しました（ :numref:`tab-her-rpbe` ）。格子定数も RPBE で求め直しています。

.. list-table:: 汎関数による違い。H は fcc サイト、被覆率1/4。格子定数は fcc の立方晶の辺の長さ（Å）、 :math:`\Delta E_\mathrm{H}` の単位は eV。今回の Ni はスピン分極あり。
   :name: tab-her-rpbe
   :align: center
   :header-rows: 1

   * - 金属
     - 格子定数（PBE）
     - 格子定数（RPBE）
     - ΔE\ :sub:`H`\ （PBE）
     - ΔE\ :sub:`H`\ （RPBE）
     - ΔE\ :sub:`H`\ （論文、RPBE）
   * - Pt
     - 3.975
     - 3.998
     - −0.471
     - −0.318
     - −0.33
   * - Cu
     - 3.629
     - 3.672
     - −0.232
     - −0.081
     - −0.05
   * - Ni
     - 3.521
     - 3.554
     - −0.557
     - −0.395
     - −0.51

汎関数を替えるだけで、3種とも :math:`\Delta E_\mathrm{H}` は0.15〜0.16 eV 上がりました。Pt と Cu では、論文の値との差が0.03 eV 以内になりました。
Pt と Cu の論文とのずれは、ほぼ汎関数の違いで説明できます。
RPBE は、PBE が分子や原子の表面への吸着を強く見積もりすぎる傾向を直すために作られた汎関数です [12]_。
一方、Pt と Cu の :math:`\Delta E_\mathrm{H}` の差は、PBE でも RPBE でも0.24 eV で変わりませんでした。

Ni だけは、RPBE にしても論文の値と0.12 eV 違いました。
論文は、スピン分極（電子のスピンの向きによる偏り）を入れずに計算しています。
Ni をスピン分極なしの RPBE で計算し直すと :math:`\Delta E_\mathrm{H}` は −0.508 eV になり、論文の値（−0.51 eV）と一致しました。
Ni は磁石になる金属（強磁性体）なので、スピン分極を入れて計算するのが本来の扱いです。
スピン分極を入れると、Ni の H の吸着は0.11 eV 弱くなり、PBE では Ni は Pd、Rh とほぼ同じ強さで H をつかみます。
その場合、 :math:`\Delta G_\mathrm{H}` だけでは、Ni の :math:`i_0` が Pt などより1桁半以上小さいことを説明できません。
この記事の計算からは、その理由は分かりません。

どちらの汎関数が実際の吸着の強さに近いかは、この比較だけでは決まりません。
分かるのは、 :math:`\Delta G_\mathrm{H}` の値そのものが、よく使われる2つの汎関数のあいだで0.15 eV ほど違い、Ni のようにスピン分極の扱いでも0.1 eV ほど変わる金属があることです。
「 :math:`\Delta G_\mathrm{H}` が0に近い金属がよい触媒」という目安で金属を比べるときは、すべての値を同じ汎関数と同じ条件で計算してそろえる必要があります。
0からの差だけで、0.15 eV より小さい違いの順位を決めることはできません。

.. _her-limits:

この計算の適用範囲
==================

この記事の数値は、次の条件で求めたものです。

* **被覆率は1/4だけです。** 表面の H が増えると H どうしの反発で吸着は弱くなり、 :math:`\Delta G_\mathrm{H}` は被覆率によって変わります。実際の電極で反応が進むときの被覆率は、金属と電位によって異なります（技術ノートの\ `被覆率、平均吸着エネルギー、微分吸着エネルギー <https://technical-notes.quemix.com/electronic/adsorption_energy.html#adsorption-coverage>`__\ ）。
* **電位、水、電解質を含みません。** 真空中の金属表面と気体の H₂ を比べています。
* **反応の速さ（障壁）は求めていません。** :math:`\Delta G_\mathrm{H}` は始めと終わりの安定さの差で、H が表面に来るときや離れるときに越える山の高さは別に計算する必要があります。
* 振動は調和振動として扱い、吸着した H のエントロピーは無視しました。温度は298.15 K、H₂ は1 barです。
* 電子の占有には幅0.02 Ryのスメアリングを使いました。Pt で幅を小さくしていくと :math:`\Delta E_\mathrm{H}` は下がり、幅0の極限との差は0.01 eV 程度と見積もられます。金属による :math:`\Delta E_\mathrm{H}` の違い（0.1 eV 以上）に比べると小さい値です。
* 表面は欠陥のない (111) 面だけです。交換相関汎関数は PBE で、RPBE に替えると :math:`\Delta E_\mathrm{H}` は0.15〜0.16 eV 上がります（Pt、Cu、Ni で確認。 :numref:`{number}節 <her-volcano>` ）。

計算の入力、出力、解析スクリプトと、Quloud での再現の手順は :doc:`reproduction` にまとめています。

参考文献
========

.. [1] P\. Giannozzi *et al.*, "QUANTUM ESPRESSO: a modular and open-source software project for quantum simulations of materials," *Journal of Physics: Condensed Matter* **21**, 395502 (2009). https://doi.org/10.1088/0953-8984/21/39/395502
.. [2] P\. Giannozzi *et al.*, "Advanced capabilities for materials modelling with Quantum ESPRESSO," *Journal of Physics: Condensed Matter* **29**, 465901 (2017). https://doi.org/10.1088/1361-648X/aa8f79
.. [3] J\. P. Perdew, K. Burke, and M. Ernzerhof, "Generalized Gradient Approximation Made Simple," *Physical Review Letters* **77**, 3865 (1996). https://doi.org/10.1103/PhysRevLett.77.3865
.. [4] A\. Dal Corso, "Pseudopotentials periodic table: From H to Pu," *Computational Materials Science* **95**, 337–350 (2014). https://doi.org/10.1016/j.commatsci.2014.07.043
.. [5] N\. Marzari, D. Vanderbilt, A. De Vita, and M. C. Payne, "Thermal Contraction and Disordering of the Al(110) Surface," *Physical Review Letters* **82**, 3296 (1999). https://doi.org/10.1103/PhysRevLett.82.3296
.. [6] S\. Baroni, S. de Gironcoli, A. Dal Corso, and P. Giannozzi, "Phonons and related crystal properties from density-functional perturbation theory," *Reviews of Modern Physics* **73**, 515 (2001). https://doi.org/10.1103/RevModPhys.73.515
.. [7] P\. Hao, Y. Fang, J. Sun, G. I. Csonka, P. H. T. Philipsen, and J. P. Perdew, "Lattice constants from semilocal density functionals with zero-point phonon correction," *Physical Review B* **85**, 014111 (2012), Table III; Erratum, *Physical Review B* **85**, 099903 (2012). https://doi.org/10.1103/PhysRevB.85.014111
.. [8] P\. Haas, F. Tran, and P. Blaha, "Calculation of the lattice constant of solids with semilocal functionals," *Physical Review B* **79**, 085104 (2009); Erratum, *Physical Review B* **79**, 209902 (2009). https://doi.org/10.1103/PhysRevB.79.085104
.. [9] J\. D. Cox, D. D. Wagman, and V. A. Medvedev, *CODATA Key Values for Thermodynamics* (Hemisphere, New York, 1989). `CODATAの表 <https://www.codata.info/resources/databases/key1.html>`__ 。
.. [10] K\. P. Huber and G. Herzberg による二原子分子の定数（NIST Chemistry WebBook, SRD 69）。 `H₂の定数 <https://webbook.nist.gov/cgi/cbook.cgi?ID=C1333740&Mask=1000>`__ 。
.. [11] J\. K. Nørskov, T. Bligaard, A. Logadottir, J. R. Kitchin, J. G. Chen, S. Pandelov, and U. Stimming, "Trends in the Exchange Current for Hydrogen Evolution," *Journal of The Electrochemical Society* **152**, J23 (2005), Table I. https://doi.org/10.1149/1.1856988 。著者の所属機関のリポジトリで\ `公開されている版 <https://orbit.dtu.dk/en/publications/0da1c248-5712-41c7-abec-16db068acf0c>`__\ 。
.. [12] B\. Hammer, L. B. Hansen, and J. K. Nørskov, "Improved adsorption energetics within density-functional theory using revised Perdew-Burke-Ernzerhof functionals," *Physical Review B* **59**, 7413 (1999). https://doi.org/10.1103/PhysRevB.59.7413

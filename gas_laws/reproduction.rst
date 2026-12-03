==============================
計算条件と再現手順
==============================

このページでは、第1回（ :doc:`argon_molar_volume` ）と第2回（ :doc:`five_gases_avogadro` ）の計算条件、Quloudで計算する手順、ダウンロードした出力から記事の数値と図を作る解析をまとめます。\
後半には、記事の結論の範囲を決めた対照計算（統計誤差、温度制御、計算精度、時間刻み）の結果を載せます。

この例題の数値は、WSL上のDockerでGROMACS 2026.2を実行して得たものです。\
Quloudの画面から投入したジョブではありません。\
Quloud用のCIF入力・トポロジー生成・ローカル実行ランナーを用いました。\
記事のArのP–V計算と5気体比較は、標準イメージの\ `混合精度 <https://technical-notes.quemix.com/md/floating_point_precision.html#mixed-precision>`__\ で実行しています。\
数値精度の影響を確かめるため、同じGROMACS 2026.2の倍精度ビルドで行った対照計算も保存しています。\
モデルYAMLとトポロジー生成処理は共通です。\
Quloudの実画面での再実行と、本番環境との出力の照合は未確認です。

.. important::

   第2回は分子の重心の速さと、5気体がいずれも約1 atmになる大まかな比較に範囲を絞っています。\
   気体ごとの1%未満の圧力差は数値条件によって動くため、物性の差とは解釈しません。\
   Quloudの実画面でのジョブ投入・編集・出力回収は未確認です。以下の操作手順は参考として示します。

入力とモデル
============

計算セルは3方向周期境界の立方体です。Arは1,000原子、H₂・N₂・O₂は各2,000原子、\
CO₂は3,000原子で、いずれも1,000分子に相当します。\
ランダムな分子の中心と向きを固定シード1101、2202、3303で生成しました。\
異なる分子の中心間を0.8 nm以上離し、周期境界を含む原子間距離も別に調べています。\
分子の識別後の原子順・分子数・質量・電荷・拘束は、実際のTPRと生成済みITPで確認しました。

.. list-table:: 登録モデルのパラメータ
   :name: tab-gas-model-parameters
   :header-rows: 1
   :class: wrap-table
   :widths: 12 22 24 42

   * - 気体
     - 質量（g/mol）
     - LJのσ（nm）、ε（kJ/mol）
     - 分子内の条件、原子電荷（e）
   * - Ar
     - 39.948
     - 0.33952、0.97105
     - 1原子。電荷0
   * - H₂
     - 2.016
     - 各H：0.2918、0.0640152
     - H–H 0.07414 nm。結合の力定数292880 kJ/mol/nm²を持ち、h-bonds指定で拘束。各Hの質量1.008 g/mol、電荷0
   * - N₂
     - 28.014
     - 各N：0.3614、0.3334648
     - N–N 0.10977 nmを拘束。各Nの質量14.007、電荷0
   * - O₂
     - 31.998
     - 各O：0.3297、0.4380648
     - O–O 0.12074 nmを拘束。各Oの質量15.999、電荷0
   * - CO₂
     - 44.009
     - C：0.2800、0.22449。O：0.3050、0.65684
     - C–Oを0.116 nmで2本拘束。角度180°、力定数500 kJ/mol/rad²。C：12.011、+0.70 e。O：15.999、−0.35 e

Arには ``argon_vrabec`` [1]_ 、H₂・N₂・O₂には ``hydrogen_iff12_6`` 、\
``nitrogen_iff12_6`` 、 ``oxygen_iff12_6`` [2]_ 、CO₂には ``co2_trappe`` [3]_ を使います。\
異なる原子種のLJパラメータの混合則はLorentz–Berthelotです。

.. note::

   登録CO₂モデルは、文献の完全な剛体TraPPEモデルをそのまま実装したものではありません。\
   数値積分上の理由から角度に調和ポテンシャルを使っており、500 kJ/mol/rad²は文献値ではありません。\
   N₂・O₂の結合も登録時に剛体化されています。\
   ここで比較するのは、これらの登録モデルを用いた古典MDです。\
   とくにH₂の回転・振動の量子効果まで再現する計算ではありません。

配布する構造と集計データ
========================

構造のZIPには、Quloudの「ファイルアップロード」でMaterialとして登録するCIFが、各条件についてシード1101、2202、3303の3つずつ入っています。

* :download:`argon_pv.zip <structures/argon_pv.zip>` — 第1回の一辺27、30、33、36、40 nmのAr（5体積×3シード）
* :download:`Ar_1000molecules.zip <structures/Ar_1000molecules.zip>` — 一辺33.3879144 nmのAr 1,000原子。第1回のP–V計算と第2回の5気体比較の両方に使います
* :download:`H2_1000molecules.zip <structures/H2_1000molecules.zip>` — H₂ 1,000分子
* :download:`N2_1000molecules.zip <structures/N2_1000molecules.zip>` — N₂ 1,000分子
* :download:`O2_1000molecules.zip <structures/O2_1000molecules.zip>` — O₂ 1,000分子
* :download:`CO2_1000molecules.zip <structures/CO2_1000molecules.zip>` — CO₂ 1,000分子
* :download:`analysis_csv.zip <data/analysis_csv.zip>` — 記事の抽出CSV・集計・座標・条件一覧

集計データには、記事に採用した33計算の時系列CSV、各シードの集計、理想気体の予測、\
P–Vフィットの共分散と推定値を含めています。\
圧力図の倍精度参考15計算の集計は ``double_pressure_reference.csv`` 、\
各シードの条件と結果は ``jobs.json`` にも含めています。\
EDR・TRRなどの大きなバイナリは、この小容量の配布ZIPには含めていません。\
原本と入力・ログ・モデル定義は計算実施者のローカル保管とし、採用出力のSHA-256を各 ``summary.json`` に記録しています。

Quloudでの設定（実画面では未確認）
==================================

以下はQuloudのソースから読み取った操作の経路です。実画面で操作を確かめた手順ではありません。\
ローカルでは、この編集後に相当する入力をQuloud用ランナーで実行しています。\
画面の操作は `Quloudオンラインマニュアル <https://manual.quloud-platform.quemix.com/>`__ を参照してください。

1. 構造のCIFを、Materialの「ファイルアップロード」で登録します。
2. 計算機能「古典分子動力学（GROMACS）」を選び、入力項目を :numref:`tab-gas-quloud-settings` のように設定します。NPTは用いません。
3. 計算開始前のRegistered状態で、Jobのファイル一覧から生成された ``nvt.mdp`` を開き、以下の行を追記します。同じキーがあれば行を置き換えてください。画面のJob設定を変更するとMDPが再生成されるため、ファイルの編集は最後に行い、保存後に内容を確かめます。新しいMDPをアップロードする必要はありません。
4. 計算が終わったら、Jobの「一括ダウンロード」で出力のZIPを取得し、 :numref:`{number}. {name} <gas-reproduction-analysis>` の解析にかけます。

.. list-table:: 画面で設定する入力項目
   :name: tab-gas-quloud-settings
   :header-rows: 1
   :widths: 28 30 42
   :class: wrap-table

   * - 入力項目
     - 第1回（ArのP–V計算）
     - 第2回（5気体の比較）
   * - 温度
     - 273.15 K
     - 273.15 K
   * - アンサンブル
     - NVT（カノニカル）
     - NVT（カノニカル）
   * - タイムステップ
     - 2 fs
     - H₂：0.5 fs、ほかの4種：2 fs
   * - ステップ数
     - 220,000（440 ps）
     - H₂：880,000、ほかの4種：220,000（いずれも440 ps）
   * - 温度制御アルゴリズム
     - V-rescale（推奨）
     - MDPの編集で確率的動力学に置き換えます
   * - 温度緩和時間
     - 0.1 ps
     - MDPの ``tau-t`` で0.1 psにします

全計算で、次の出力設定を ``nvt.mdp`` に追記・確認します。

.. code-block:: ini

   gen-seed = 1101
   ld-seed = 101101
   nstcalcenergy = 50
   nstenergy = 50
   nstlog = 5000
   nstxout-compressed = 500
   nstxout = 500
   nstvout = 500
   comm-mode = Linear
   nstcomm = 100
   rlist = 1.2
   rcoulomb = 1.2
   rvdw = 1.2
   DispCorr = no

シード2202と3303では、 ``gen-seed`` と ``ld-seed`` をそれぞれ2202と102202、3303と103303にします。\
入力の ``coulombtype = PME`` は、電荷のないAr・H₂・N₂・O₂では実行時にコンテナが ``Cut-off`` に変更します。\
正味電荷が0でも各原子に電荷を持つCO₂ではPMEが維持されます。\
設定が反映されたかは、アップロード時のMDPだけでなく、実行後の ``mdout.mdp`` とTPRの設定で確かめます。

5気体の比較では、分子内運動と並進の熱の分配を整えるため、\
RegisteredのJobで次も変更します。これはGROMACSの確率的動力学（SD）によるNVTです。

.. code-block:: ini

   integrator = sd
   tcoupl = no
   tc-grps = System
   ref-t = 273.15
   tau-t = 0.1
   pcoupl = no

``tcoupl = no`` でも、 ``sd`` 自体の\ `摩擦と乱数 <https://technical-notes.quemix.com/md/stochastic_thermostats.html#langevin-integration>`__\ が熱浴を表します。\
今回の軌跡を使って実在気体の拡散係数や衝突時間を議論することはしません。\
H₂は時間刻みが0.5 fsなので、出力間隔を ``nstcalcenergy = nstenergy = 200`` 、\
``nstxout = nstvout = nstxout-compressed = 2000`` 、 ``nstlog = 20000`` とします。\
どの気体も全体440 psのうち、40 psより後の400 psを測定区間にします。

.. important::

   この記事の混合精度での比較を再現するときは、時間刻みをH₂は0.5 fs、ほかは2 fsにし、表の値より小さくしないでください。\
   `拘束力による圧力 <https://technical-notes.quemix.com/md/constraints.html#constraint-degrees-of-freedom>`__\ の数値誤差は、刻みを小さくするだけでは改善せず、\ `むしろ大きくなる条件 <https://technical-notes.quemix.com/md/floating_point_precision.html#precision-constraints>`__\ があります。\
   これは今回の条件を再現するための指定で、圧力が時間刻みについて収束していることを意味しません。

.. _gas-reproduction-pme:

CO₂はCoulomb項の\ `カットオフとPME格子間隔 <https://technical-notes.quemix.com/md/long_range_electrostatics.html#pme-parameters>`__\ をともに5倍（1.2 nmを6.0 nm、0.12 nmを0.6 nm）にしています [4]_ 。\
LJ項のカットオフ1.2 nmは変えません。

.. code-block:: ini

   coulombtype = PME
   rlist = 6.0
   rcoulomb = 6.0
   rvdw = 1.2
   fourierspacing = 0.6
   pme-order = 4
   ewald-rtol = 1e-5
   lincs-order = 4
   lincs-iter = 1

この調整は\ `数値誤差 <https://technical-notes.quemix.com/md/long_range_electrostatics.html#ewald-errors>`__\ が0になることを意味しません。\
倍精度・LINCS次数8・反復2の参考条件で、同じ4つの状態からそれぞれ10ステップ進め、\
この設定と元の1.2 nm／0.12 nm設定の圧力を比べました。\
圧力差は各短区間の平均で−0.00070〜−0.00082 bar、瞬間値では最大0.00083 barでした。\
一方向の差があり、参考値の統計標準誤差と同程度です。\
400 ps平均の系統誤差の上限を与える検証ではなく、長時間のPME収束確認は残っています。

全5種で記事の混合精度SDには ``lincs-order = 4`` 、 ``lincs-iter = 1`` を使います。\
倍精度CO₂の参考値（ :numref:`tab-precision-reference` ）だけは次数8・反復2です。

.. _gas-reproduction-analysis:

出力と解析
==========

Jobの一括ダウンロードで得たZIPを一つのフォルダへ集め、次のスクリプトに渡します。\
ZIPの名前は問いません。解析はファイルの内容から気体・分子数・質量・体積を読み取ります。\
必要な出力は ``nvt.edr`` 、 ``nvt.tpr`` 、 ``nvt.trr`` 、 ``nvt.log`` です。\
座標のみのXTCやQuloudJob.mdでは、ここで行う保存速度の解析を代替できません。\
今回のNVTのEDRにはVolume項がないため、体積はTRRのセル行列の行列式から読みます。\
全保存フレームでの一定性と、TPRおよびGROとの一致を確認しています。

* :download:`analyze_gases.py <scripts/analyze_gases.py>` ：EDRの抽出、TPRの分子ID・質量とTRRの速度による重心速度解析。
* :download:`theory.py <scripts/theory.py>` ：MDと独立した理想気体の予測。
* :download:`make_figures.py <scripts/make_figures.py>` ：抽出データから図と集計を生成。

3本のスクリプトを同じフォルダへ保存し、次のように実行します。

.. code-block:: bash

   python analyze_gases.py downloaded_zips --out analysis
   python theory.py --out analysis
   python make_figures.py analysis --figures figures

Python 3、NumPy、Matplotlib、GROMACS 2026.2を使います。\
``gmx`` が別名なら ``--gmx gmx_mpi`` のように指定できます。\
全6図を出力ZIPから作る場合は、混合精度の本文用33計算に加え、\
5気体×3シードの倍精度参考計算の出力も必要です（合計48計算）。\
倍精度は標準Quloudから取得できた出力ではなく、今回のローカル検証用の結果です。\
既存の図を再生成する場合は、配布済みの集計データを使えます。\
``analysis_csv.zip`` を展開して\
``python make_figures.py analysis --figures figures`` を実行します。この場合、GROMACSは必要ありません。

``analyze_gases.py`` は、TRRから保存された速度を読み、分子ごとに\
:math:`\boldsymbol{v}_{\mathrm{COM}}=\sum_i m_i\boldsymbol{v}_i/\sum_i m_i`\
を計算します。位置の有限差分は使いません。\
結合長の検査だけに周期境界の最小像を用いています。\
``theory.py`` は、SIで厳密に定義されたBoltzmann定数とAvogadro定数 [5]_ の積から気体定数を求めています。

生データの ``energy_raw.csv`` と ``velocity_raw.csv`` 、ブロック長ごとの ``block_scan.csv`` 、\
各計算の ``summary.json`` を出力します。\
圧力の単位はbar、温度はK、エネルギーはGROMACSのkJ/mol表示です。\
エネルギーは1分子あたりに割った値ではありません。\
TRRの速度の単位nm/psを1,000倍してm/sへ換算しています。\
``velocity_raw.csv`` の ``mean_com_speed_squared_m2_s2`` 列を測定区間で時間平均し、その平方根を記事の二乗平均平方根速度としています。\
原子ごとの速さや、速さそのものの算術平均とは異なります。

.. _gas-reproduction-statistics:

統計誤差と有限サイズ
====================

圧力と速さの二乗について、測定区間を5、10、20、40、80 psのブロックに分け、\
`ブロック平均 <https://technical-notes.quemix.com/thermo/gas_pressure.html#block-average>`__\ の標準偏差をブロック数の平方根で割った平均の標準誤差を求めます。\
短い対照計算では、4ブロック以上を取れるブロック長だけを使います。\
各計算では、使ったブロック長の中で最大の標準誤差を採用します（この選び方の注意は技術ノートの\ `ブロック長を変えたときの平坦部 <https://technical-notes.quemix.com/md/statistical_errors.html#block-average-correlation-time>`__）。\
3シードをまとめた誤差は、シード間の標準誤差と、各シード内のブロック誤差を伝播した値の大きい方です。\
図の誤差棒は1標準誤差で、95%信頼区間ではありません。\
3シードしかないので、小さな差の検出には向きません（\ `独立な軌跡が少ないときの信頼区間 <https://technical-notes.quemix.com/md/statistical_errors.html#replica-errors>`__）。

P–Vフィットは一辺30、33、33.3879144、36 nmの4点について :math:`P=a/V_m+b` の係数を両方自由に決めます。\
推定体積は :math:`a/(1.01325-b)` です。\
体積ごとの圧力を同じシードで対応づけて求めた共分散と、各シード内で同時刻のブロックを対応づけて求めた共分散を使い、\ `推定体積の誤差へ伝播させます <https://technical-notes.quemix.com/md/statistical_errors.html#error-propagation>`__\ 。\
この誤差には、相互作用モデル、積分条件、有限サイズによる偏りは含めません。

全系の重心運動を除くと\ `3自由度が失われ <https://technical-notes.quemix.com/thermo/gas_pressure.html#pressure-degrees-of-freedom>`__\ 、単原子の理想系では圧力の期待値が\
:math:`(N-1)/N` 倍になります。1,000粒子では圧力の期待値が0.1%下がります。\
この式は重心速度を厳密に0に保つ場合のものです。\
`確率的動力学では乱数によって除去の間にも重心速度が生じる <https://technical-notes.quemix.com/md/stochastic_thermostats.html#global-vs-local-thermostat>`__\ ため、実際の重心速度も保存速度から検査しています。\
今回のSDのEDR平均温度は273.28〜273.43 Kで、出力をそのままCSVへ記録しています。\
TPRで温度計算に使う\ `自由度 <https://technical-notes.quemix.com/md/constraints.html#constraint-degrees-of-freedom>`__\ はArが2,997、二原子分子が4,997、CO₂が6,997です。\
拘束だけを除いた自由度（それぞれ3,000、5,000、7,000）で同じ運動エネルギーを換算すると、各気体とも273.15 K付近になります。\
この換算値と元の温度は ``temperature_dof.csv`` に分けて保存しています。

この重心運動の扱いの違いは、第1回のAr（V-rescale、33.3879 nm、1.01184 bar）と第2回のAr（SD、1.01260 bar）の圧力の差にも関係します。\
V-rescaleでは重心を除いた2,997自由度に温度を合わせるのに対し、SDでは重心除去の間にも乱数による全系の運動が生じます。\
SDの保存速度では全系重心の速さが最大約27〜33 m/sあり、温度を3,000自由度で換算すると273.16 K付近になります。\
第1回の単純な0.1%補正を、そのまま第2回へ当てはめることはできません。\
分子数2,000のArも同じ数密度で比較し、分子数の影響を調べています（ :numref:`tab-gas-controls` ）。\
文献値との細かい差をモデル固有の非理想性と呼ぶ前に、こうした影響を区別する必要があります。

Arの圧力の二体近似による予測
============================

第1回の :numref:`fig-argon-pv` の下段に示した予測の求め方です。\
ArのLJポテンシャルを :math:`u(r)=4\epsilon[(\sigma/r)^{12}-(\sigma/r)^6]` とし、\
カットオフ :math:`r_c=1.2` nmでポテンシャルをシフトした二体分布を使います。\
圧力に寄与する\ `第二ビリアル <https://technical-notes.quemix.com/thermo/gas_pressure.html#second-virial-coefficient>`__\ の係数を次の数値積分で求めます。

.. math::

   \begin{aligned}
   B_{2,P}&=-\frac{2\pi N_A}{3RT}
     \int_0^{r_c}r^3 u'(r)g(r)\,dr,\\
   g(r)&=\exp\!\left[-\frac{u(r)-u(r_c)}{RT}\right].
   \end{aligned}

式のエネルギーと気体定数は同じ単位系にそろえます。\
``theory.py`` はモデルのσ、ε、カットオフだけを入力とし、MD圧力を読みません。\
圧力用の係数は約−15.772 cm³/molで、積分点数を50,000から100,000へ増やした差は約10⁻⁹ cm³/molでした。\
ポテンシャルをカットオフで0へシフトし、力をそこで打ち切ったモデルの係数です。\
打ち切りのないLJの第二ビリアルとは区別しています。

希薄な二体近似と全体の重心運動の除去を組み合わせた予測は、\
各体積の実測平均温度を :math:`\overline{T}` として、次の式です。

.. math::

   \begin{aligned}
   P_{\mathrm{pred}}&=\frac{RT}{V_m}
      \frac{N-1}{N}\left(1+\frac{B_{2,P}}{V_m}\right)
      \frac{\overline{T}}{T},\\
   T&=273.15\ \mathrm{K},\quad N=1000.
   \end{aligned}

温度の小さな違いにはこの式の一次補正を使い、係数の温度微分や三体以上の項は含めていません。\
``argon_virial.json`` に係数と積分条件、``argon_deviations.csv`` に6体積の予測・測定・残差を保存しています。\
圧力を自由フィットした係数とは独立した比較です。

温度制御と計算精度による違い
============================

V-rescaleでは全体の温度が約273 Kでも、CO₂の並進が過熱しました。\
その結果を :numref:`tab-vrescale-reference` に示します。\
各試行の温度も含む数値は配布データの ``vrescale_reference.csv`` に保存しています。\
H₂の2 fs・シード2202はLINCS警告で停止したため、平均値を載せていません。\
成功した試行も含め、分子間の細かな物性比較には採用していません。

.. csv-table:: V-rescaleの試行結果（混合精度、40〜440 ps）
   :name: tab-vrescale-reference
   :file: analysis/vrescale_table.csv
   :header-rows: 1
   :widths: 37 21 21 21
   :class: wrap-table

全体の温度制御だけでは、希薄な気体の並進と内部運動の温度が短時間でそろうとは限りません。\
標準設定の適用範囲を考える際にも、この区別が必要です。\
SDでは熱浴が各原子に直接作用するため、熱平衡の分布を作る方法として使っています。

圧力の計算精度依存性を :numref:`tab-precision-reference` に示します。\
比較の温度制御はどちらもSDで、各3シード・400 psの時間平均です。\
これらは計算設定ごとの記録であり、気体間の物性差を測定した表ではありません。\
原データの ``gas_summary.csv`` と ``precision_reference.csv`` も同じ扱いです。

.. csv-table:: 混合精度と倍精度の参考比較（平均±1統計標準誤差）
   :name: tab-precision-reference
   :file: analysis/precision_reference.csv
   :header-rows: 1
   :widths: 15 28 28 29
   :class: wrap-table

CO₂では倍精度への変更とLINCS条件の変更が同時に入っています。\
同じ1 fs・シード1101・100 ps測定の倍精度対照で、次数4・反復1は1.02000 ± 0.00390 bar、\
次数8・反復2は1.00899 ± 0.00390 barでした。\
また同シードの混合精度・1 fs・400 psでは1.08705 ± 0.00143 barでした。\
H₂の0.25 fs対照も、混合精度400 psで1.04090 ± 0.00077 bar、倍精度100 psで1.01504 ± 0.00105 barです。\
計算精度、拘束の解法、時間刻み、測定長を\ `混同せずに比べる <https://technical-notes.quemix.com/md/floating_point_precision.html#precision-checks>`__\ 必要があります。\
次数8・反復2でも収束を示したわけではありません。\
より高い次数・反復や別解法との比較、PMEの長時間比較を行うまでは、CO₂の−0.69%という参考値を物性として使いません。

Ar・O₂の混合精度SDの値は、各3シードを新しい出力先で一度ずつ計算し直したものです。\
最初に計算した6条件は、同じ出力先に対する実行キューの重複が疑われ、各入力と出力を一対一に保証できないため解析から除外しました。\
記録だけからは実際の上書きの有無を確定できないため、正常終了の印があるものも採用していません。

倍精度の参考計算
================

時間刻みと粒子数を変えた結果を :numref:`tab-gas-controls` に示します。\
すべて倍精度の確率的動力学で、CO₂のLINCSは次数8・反復2です。\
H₂・CO₂は同じ初期構造のシード1101を比べています。\
Arは各3シードを集計しています。

.. list-table:: 時間刻み・粒子数を変えた対照計算
   :name: tab-gas-controls
   :header-rows: 1
   :class: wrap-table
   :widths: 12 14 14 18 42

   * - 気体
     - 分子数
     - 刻み（fs）
     - 測定（ps）
     - 圧力±1標準誤差（bar）
   * - H₂
     - 1,000
     - 0.5
     - 400
     - 1.01431 ± 0.00057
   * - H₂
     - 1,000
     - 0.25
     - 100
     - 1.01504 ± 0.00105
   * - CO₂
     - 1,000
     - 2
     - 400
     - 1.00679 ± 0.00167
   * - CO₂
     - 1,000
     - 1
     - 100
     - 1.00899 ± 0.00390
   * - Ar
     - 1,000
     - 2
     - 400
     - 1.01260 ± 0.00040
   * - Ar
     - 2,000
     - 2
     - 400
     - 1.01245 ± 0.00030

元データは配布ZIPの ``numerical_controls.csv`` と各計算の ``summary.json`` です。\
この表の倍精度に限れば、時間刻みを半分にした結果や、Arの分子数を倍にした結果との差は、今回見積もった統計誤差と同程度以下でした。\
ただし、短い対照は測定区間が100 psで、時間刻みや有限サイズについて高精度な収束を保証するものではありません。\
また、この記事の本文で使った混合精度の圧力について、同じことが言えるわけではありません（ :numref:`tab-mixed-timestep` ）。

混合精度の時間刻み依存性
========================

混合精度で時間刻みを変えた結果を :numref:`tab-mixed-timestep` に示します。\
すべてSD、シード1101、1,000分子、最初の40 psを除いた400 psの測定です。\
LINCSは次数4・反復1で、CO₂のPMEはカットオフ6 nm・格子間隔0.6 nmです。

.. csv-table:: 混合精度で刻みを半分にした対照（平均±1統計標準誤差）
   :name: tab-mixed-timestep
   :file: analysis/mixed_timestep_controls.csv
   :header-rows: 1
   :widths: 12 15 45 28
   :class: wrap-table

H₂では0.5 fsから0.25 fsへ、CO₂では2 fsから1 fsへ変えると、圧力のずれは数%まで増えました。\
今回の混合精度の圧力は、時間刻みについて収束した数値ではありません。\
:numref:`fig-five-gas-pressure` の倍精度系列は、別の数値精度で得た参考結果を並べたもので、混合精度の刻み依存性を補正した値ではありません。

.. _gas-reproduction-correlation:

時間相関と追加の対照
====================

測定区間の前半・後半の温度と圧力、結合長、CO₂の角度、全系の重心速度は\
``stability.csv`` に保存しています。\
採用した5気体の各シードについて、前半と後半の平均圧力の差の絶対値は最大約0.0028 barでした。\
ブロック長ごとの誤差は ``block_scan.csv`` で確認できます。\
温度制御中は熱浴とエネルギーを交換するため、全エネルギーの保存を合否基準にはしていません。\
温度・エネルギーの時系列は ``energy_raw.csv`` に分けて保存しています。

``autocorrelation.csv`` に圧力の\ `積分自己相関時間 <https://technical-notes.quemix.com/md/statistical_errors.html#integrated-autocorrelation-time>`__\ を併記しています。\
標本間隔は0.1 psで、自己相関の隣接2項の和が\ `初めて非正となる前まで <https://technical-notes.quemix.com/md/statistical_errors.html#autocorrelation-estimation>`__\ を積分しました。\
独立な標本なら積分時間は標本間隔の半分になる定義です。\
今回の採用計算の推定値は約0.062〜0.133 psで、5 ps以上のブロックより短い値でした。\
短い記録からの推定であり、平衡化や全ての遅い変動の不存在を証明する指標ではありません。\
80 psブロックは5個しかないため、その誤差推定が粗い点にも注意してください。

二原子分子の速さがそろって理論値より約0.07%低い理由の切り分けは未完了です。\
速度の保存時刻と拘束・有限時間刻みの影響も含めた対照が必要で、熱浴の種類だけを原因と決めていません。

Arのシード1101では、リスト更新を10ステップ、リスト半径1.3 nm、\
``verlet-buffer-tolerance = -1`` に固定した440 psの対照も行いました。\
ログでも0.1 nmのバッファを確認し、40〜440 psの平均圧力は1.01145 ± 0.00062 barでした。\
元の自動調整（100ステップ、バッファ0）での1.01192 ± 0.00066 barとの差は、統計誤差より小さい値です。\
1条件の確認であり、他の気体や密度すべてのリスト収束を保証するものではありません。

N₂の倍精度SDでは、熱浴の緩和時間を0.1 psから10 psへ弱めた対照を追加しました。\
全640 psのうち最初の240 psを除いた400 psで、圧力は1.01492 ± 0.00444 bar、\
重心rms速さは493.72 ± 1.11 m/sでした。\
同シードの0.1 ps条件は1.01162 ± 0.00070 bar、493.14 ± 0.32 m/sで、差は合成した統計標準誤差以内でした。\
弱い熱浴では相関時間も長く、より長い測定が必要です。\
CO₂での同じ弱熱浴対照は未実施で、すべてのモデルが熱浴の強さに依存しないことを示したわけではありません。\
これらの条件と数値は ``review_controls.csv`` にも記録しています。

参考文献
========

.. [1] J\. Vrabec, J. Stoll and H. Hasse, A Set of Molecular Models for Symmetric Quadrupolar Fluids, J. Phys. Chem. B **105**, 12126–12133 (2001). https://doi.org/10.1021/jp012542o
.. [2] S\. Wang, K. Hou and H. Heinz, Accurate and Compatible Force Fields for Molecular Oxygen, Nitrogen, and Hydrogen to Simulate Gases, Electrolytes, and Heterogeneous Interfaces, J. Chem. Theory Comput. **17**, 5198–5213 (2021). https://doi.org/10.1021/acs.jctc.0c01132
.. [3] J\. J. Potoff and J. I. Siepmann, Vapor–Liquid Equilibria of Mixtures Containing Alkanes, Carbon Dioxide, and Nitrogen, AIChE J. **47**, 1676–1682 (2001). https://doi.org/10.1002/aic.690470719
.. [4] GROMACS 2026.2, `MDP options, Ewald <https://manual.gromacs.org/2026.2/user-guide/mdp-options.html#ewald>`__ 、 `gmx energy <https://manual.gromacs.org/2026.2/onlinehelp/gmx-energy.html>`__ 。
.. [5] BIPM, `The International System of Units: Defining constants <https://www.bipm.org/en/measurement-units/si-defining-constants>`__ 。

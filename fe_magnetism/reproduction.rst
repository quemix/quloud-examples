計算条件と再現手順
==================

:doc:`compression` の圧縮曲線は、格子を固定した構造を一つずつQuloudに登録し、自己無撞着電子状態計算（SCF）を行って作れます。
まず2.83 Åのbcc原始胞でスピンの設定だけを変えれば、2件で磁性によるエネルギー差を確かめられます。
配布した出力から図を作る場合は :numref:`{number}. {name} <fe-analysis>` に進んでください。

計算環境と配布ファイル
----------------------

2026年12月にQuloud v7.0.3の生成器で入力を作り、手元のDockerイメージ
``qegnu-local:latest`` のQuantum ESPRESSO 7.5で計算しました。スメアリング幅を狭めた追加計算には1 MPIプロセス、それ以外には2 MPIプロセスを使い、各プロセスを1 OpenMPスレッドで実行しました。
Quloudの実画面での再実行と、本番環境との出力の照合は未確認です。

* :download:`bccとhcpの構造39件（CIFのZIP） <data/fe_structures.zip>` 。理想格子と分率座標から作成しました。
  ZIPを展開して使う構造を1件ずつMaterialとして登録します。
* :download:`記事で使ったSCFの入出力105組（ZIP） <data/fe_scf_outputs.zip>` 。
  PAWの主系列・感度試験69件、USPPの相の比較25件のほかに、固定構造でカットオフを調べるための7件とスメアリング幅を調べるための4件を収めました。
  カットオフ試験の8条件のうち、PAWのbcc・71 Ryは主系列と同じ条件・同じ全エネルギーなので、その出力を兼用します。
  各ジョブの ``output/`` に最終の ``QuloudJob.scf.in`` と ``QuloudJob.scf.out`` を収めました。
  波動関数・電荷密度、再計算前の出力、図表に使わない比較ジョブ、UPFは含めていません。
* :download:`解析スクリプト analyze_fe.py <scripts/analyze_fe.py>` 。Python 3.10以降、NumPy、Matplotlibを使います。

構造の用意
----------

bccのファイル名の ``a2.83`` は立方体の一辺 :math:`a` （Å）です。
``fe_bcc_prim_a2.83.cif`` は1原子の原始胞で、モデラーに表示される3辺は :math:`\sqrt{3}a/2=2.45085` Å、3角は109.47122°です。
``fe_bcc_conv_a2.83.cif`` は2原子の慣用胞で、3辺は2.83 Å、3角は90°です。原始胞の体積は慣用胞の半分です。

hcpは底面の角 :math:`\gamma=120^\circ`、ほかの2角が90°の六方晶です。
2原子セルにFeを分率座標 (0, 0, 0) と (2/3, 1/3, 1/2) で置きます。
原子当たり体積 :math:`V` と軸比 :math:`r=c/a` を決めると、CIFに書く3辺は :eq:`eq-fe-hcp-cell` で求まります。

.. math::
   :label: eq-fe-hcp-cell

   \begin{aligned}
   V &= \sqrt{3}\,a^2 c / 4,\\
   a=b &= (4V/(\sqrt{3}\,r))^{1/3},\\
   c &= r a .
   \end{aligned}

例えば ``fe_hcp_v10.30_ca1.58.cif`` は :math:`V=10.30` Å³/原子、 :math:`r=1.58` で、辺は2.46922027、2.46922027、3.90136803 Åです。
配布CIFは空間群P1として全原子を明示しています。体積を保って軸比を変えるときは、式のとおり底面の2辺と高さをともに変えます。
配布CIFはセルを変換せずに登録します。操作はマニュアルの\ `原子構造の登録 <https://manual.quloud-platform.quemix.com/source/jobs_and_models_atom.html>`__\ を参照してください。

擬ポテンシャルの選択
--------------------

`計算 Job の登録 <https://manual.quloud-platform.quemix.com/source/calculation.html>`__\ で計算ソフト「Quantum ESPRESSO」、
計算機能「自己無撞着電子状態計算（SCF）」、交換相関汎関数「GGA-PBE」を選びます。
v7.0.3で新規に作るときは、次の2か所を順に設定します。

1. 「擬ポテンシャルセット」を既定の「Ultrasoft (rrkjus)」から **「PAW (kjpaw)」** に変えます。
   既定のセットではFeに ``Fe.pbe-spn-rrkjus_psl.1.0.0.UPF`` が入ります。
2. **「Feの擬ポテンシャル」** で ``Fe.pbe-spn-kjpaw_psl.1.0.0.UPF`` を選びます。
   セットを変えた直後の先頭候補は ``Fe.pbe-n-kjpaw_psl.1.0.0.UPF`` （46／237 Ry）です。
   ファイル名の ``spn-kjpaw`` とカットオフの71／496 Ryを確認します。

主系列と比較系列は、どちらもPSLibrary 1.0.0のスカラー相対論的なFeのデータで、3s・3pを含む16価電子です。
由来は\ `PSLibrary <https://dalcorso.github.io/pslibrary/>`__\ と\ `Quantum ESPRESSOのFe一覧 <https://pseudopotentials.quantum-espresso.org/legacy_tables/ps-library/fe>`__\ を参照してください。
同名で生成版の異なるUPFを区別するため、手元の計算に使ったファイル（atomic 7.3.1で生成）のSHA-256を示します。上がPAW、下がUSPPです。

.. code-block:: text

   c2cb1778131c8a79d0bdde257b994873e22f39546d86f6e45fdff7476033f641
   766a7d0e4d13dbfcaef2eab4749beccda05203fa58c374f6190bf81875ece70e

各体積のSCF
-----------

再現するPAWの69件を :numref:`tab-fe-jobs` に示します。「コリニア磁性」を選ぶと
「Feの初期スピン（starting_magnetization）」が表示されます。原始胞のFMは0.4、慣用胞のFMは0.2を入れます。
この値は価電子数に対する初期スピン分極の割合です。「非磁性」には初期スピンの入力はありません。

.. list-table:: PAWの構造・スピン・k点の組合せ。格子定数はÅ、体積はÅ³/原子
   :name: tab-fe-jobs
   :header-rows: 1
   :align: center
   :class: wrap-table

   * - 構造と範囲
     - スピン
     - kグリッド
     - 件数
   * - bcc原始胞、2.30–2.90を0.05刻み、さらに2.83
     - FMとNM
     - 12³
     - 28
   * - bcc慣用胞、2.30、2.50、2.83
     - FM
     - 10³
     - 3
   * - bcc原始胞、2.30、2.35
     - FM
     - 18³と24³
     - 4
   * - bcc原始胞、2.68、2.72、2.76、2.80、2.83、2.86、2.90
     - FMとNM
     - 18³
     - 14
   * - hcp、9.40–10.90を0.30刻み。各体積で軸比1.53、1.58、1.63
     - NM
     - 18×18×12
     - 18
   * - bcc原始胞2.80／hcp体積10.00・軸比1.58
     - FM／NM
     - 24³／24×24×16
     - 2

USPPの交差圧を再現するには、同じ表のbcc原始胞18³の低圧側7点（FM）とhcpの18×18×12の18点（NM）を、
セット「Ultrasoft (rrkjus)」、Feのファイル ``Fe.pbe-spn-rrkjus_psl.1.0.0.UPF`` で計算します。
:numref:`tab-fe-pp` の対照は、bcc原始胞2.83 Å（FM、12³）とhcpの体積10.30・軸比1.58（NM、12×12×8）です。
両方の構造で各擬ポテンシャルを使い、波動関数／電荷密度のカットオフを71／496 Ry、100／800 Ryの2通りにします。

スメアリング幅の確認には、同じ2構造でPAWの71／496 Ryを使い、bccを18³、hcpを18×18×12にします。
幅0.02 Ryの結果は主系列から取り、0.01 Ryと0.005 Ryの結果は追加計算から取ります。hcpの最終バンド数は主系列が30、追加計算が20です。

主系列の画面設定を :numref:`tab-fe-ui` に示します。kグリッドには :numref:`tab-fe-jobs` の各軸の値を入れます。

.. list-table:: SCFの画面設定
   :name: tab-fe-ui
   :header-rows: 1
   :align: center
   :class: wrap-table

   * - 入力項目
     - 設定値
   * - 交換相関汎関数／荷電状態
     - GGA-PBE／0
   * - k グリッドオフセット（a・b・c 軸）／対称性利用
     - 3軸とも無効／有効
   * - 電子占有数スメアリング／スメアリング幅
     - Marzari-Vanderbilt／0.02 Ry
   * - 平面波カットオフエネルギー
     - 71 Ry
   * - 密度・ポテンシャルカットオフエネルギー
     - 496 Ry
   * - SCF 最大反復回数／SCF 収束閾値（エネルギー）
     - 100／1e-8 Ry
   * - 対角化手法
     - Davidson
   * - ファンデルワールス補正／有効遮蔽媒質
     - どちらも無効

画面でパラメータを保存した後、実行前の「Registered」のときに「ファイル」から ``QuloudJob.scf.in`` を開いて編集します。
``&electrons`` の次の行に以下の1行を加え、保存します。パラメータを保存し直した場合は入力が再生成されるので、混合係数をもう一度確認します。
操作は\ `ファイルの管理 <https://manual.quloud-platform.quemix.com/source/files.html>`__\ にあります。

.. code-block:: text

   mixing_beta = 0.3

生成された入力はbcc原始胞で ``ibrav = -3``、慣用胞で ``ibrav = 1``、hcpで ``ibrav = 4`` です。
どのbcc入力でも ``A`` は立方体の一辺です。hcpでは ``A`` と ``C`` をCIFの辺と照合します。
各点では格子を固定し、SCFの応力からその体積での圧力を読みます。セルを指定圧力で緩和する計算機能は別の「格子定数最適化」です。

結果ファイルと実行時間
----------------------

`Job の実行 <https://manual.quloud-platform.quemix.com/source/runjob.html>`__\ に従って実行し、
「ファイル」で ``QuloudJob.scf.out`` のSCF収束（``convergence has been achieved``）と正常終了（``JOB DONE.``）を確認します。

* 「SCF」カードの全エネルギーは最後の ``!    total energy`` です。単位はRy/セルで、hcpとbcc慣用胞では2で割ると原子当たりになります。
  1 Ryは約13.60569 eVです。PAWの出力では交換相関の表記が ``SLA PW PBX PBC`` になります。
* 「応力・圧力」カードの圧力は最終応力の ``P=`` です。kbarを10で割るとGPaです。
  FeのPAWの推奨最小カットオフ（71／496 Ry）では、この圧力は平衡付近のbccで数GPa低く出ます。
  数GPaの精度で圧力を比べるには、カットオフを上げて応力の収束を確認するか、複数の体積で計算した :math:`E(V)` の傾きから圧力を求めます。
* 磁気モーメントは結果カードにはありません。出力の最後の ``total magnetization`` （:math:`\mu_{\mathrm B}` /セル）を読みます。
  非磁性の計算ではこの行は出ません。

例えば2.83 Åのbcc原始胞（12³）の全エネルギーは、FMで−329.26424298 Ry、NMで−329.22602015 Ryです。
差は−520.0 meV/原子で、FMのモーメントは2.18 :math:`\mu_{\mathrm B}` /原子です。
hcpの ``fe_hcp_v10.30_ca1.58.cif`` （NM、18×18×12）では−658.51583955 Ry/セル、最終応力から求めた圧力は−68.39 kbarです。

:numref:`tab-fe-jobs` の69件を手元の2 MPIで実行したとき、bcc原始胞の12³はFMが1件20–47秒、NMが7–14秒でした。
hcpの18×18×12は1件135–206秒（18件で約49分）、24×24×16は309秒でした。
合計で延べ約89分です。いずれも最終出力末尾の ``PWSCF ... WALL`` です。ジョブの起動待ちや再計算前のSCFの時間は含みません。
hcp全件とbcc慣用胞の2.83 ÅのFMでは、最高バンドの占有が残り、手元のランナーがバンド数を20から30に増やして再計算しました。
これらの配布入力は最終回のコピーで ``&system`` に ``nbnd = 30`` があります。出力の ``number of Kohn-Sham states`` で確認できます。

.. _fe-analysis:

出力からの表と図の再生成
------------------------

「一括ダウンロード」で保存したジョブごとのZIPをフォルダ（例では ``downloads`` ）に集めます。
配布した手元計算を使う場合は、同じフォルダに ``fe_scf_outputs.zip`` だけを入れます。
ZIPは展開せず、ダウンロードした解析スクリプトを次のように実行します。

.. code-block:: bash

   python3 -m pip install numpy matplotlib
   python3 analyze_fe.py downloads --out fe_results

展開済みのフォルダも読めます。スクリプトは同じ階層の最終の入出力を対にして、セル、スピン、擬ポテンシャル、カットオフ、k点、スメアリング幅を判別します。
ジョブ名は自由です。同じ条件を異なる環境で実行した場合はフォルダを分けます。
2件から始めても各点と同一体積のFM・NMの差を読めます。 :numref:`tab-fe-analysis` に配布ZIP全体で再生成できる値を示します。

.. list-table:: 解析結果（CSV）の読み方
   :name: tab-fe-analysis
   :header-rows: 1
   :align: center
   :class: wrap-table

   * - ファイル
     - 算出した量
   * - ``points.csv`` ／ ``timing.csv``
     - 各ジョブの構造・条件、原子当たりのエネルギー・モーメント、応力から求めた圧力、WALL秒／条件別の件数・最短・最長・延べ秒
   * - ``pairs.csv`` ／ ``eos.csv`` ／ ``enthalpy.csv``
     - PAWのbcc原始胞12³での同一体積のFM−NMエネルギー差／平衡量と当てはめ範囲／同じ外圧でのFM−NMエンタルピー差
   * - ``hcp_axis_ratio.csv`` ／ ``phases.csv``
     - 各体積の最適軸比／同圧でのhcp NM−bcc FMのエンタルピー差。bcc NM系列もある場合はhcp NM−bcc NMを併記
   * - ``phase_summary.csv`` ／ ``k_checks.csv`` ／ ``cutoff_checks.csv``
     - 交差圧と感度、交差点の両相の体積とbccのモーメント／密なk点と元のk点のエネルギー差／固定構造でのhcp−bccのエネルギー差
   * - ``pressure_checks.csv``
     - bcc FM（12³）の応力から得た圧力と、同じ体積での :math:`-\mathrm{d}E/\mathrm{d}V` の比較。後者は71／496 Ryの6点に当てはめた値
   * - ``smearing_checks.csv``
     - PAWの固定構造で求めたスメアリング幅ごとのhcp NM−bcc FMのエネルギー差とhcpのバンド数

出力先には :numref:`fig-fe-cell` 、 :numref:`fig-fe-energy` 、 :numref:`fig-fe-moment` 、 :numref:`fig-fe-phases` のPNGもできます。
3次のBirch–Murnaghan式では、エネルギーが :math:`V^{-2/3}` の3次多項式で表せます。
最小二乗で係数を決め、走査した体積範囲内の極小で :math:`B_0=V_0 E''(V_0)` を求めます。
各相で :math:`-E'(V)=P` を満たす体積を選び、共通圧力域の中で :math:`E+PV` の差が符号を変える位置を二分法で求めます。
``phase_summary.csv`` の ``main`` が本文の交差圧です。``constant_k_offsets`` は各相の代表1点で測ったk点差だけエネルギー曲線を上下に動かした試算です。

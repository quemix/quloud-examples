計算条件と再現手順
==================

:doc:`quench` の数値は、手元のDockerでLAMMPS（22 Jul 2025 Update 4）を1プロセス・1スレッドで実行した結果です。
配布する21件はQuloud v7.0.3の入力生成器で作りました。256原子の結晶参照と種345678の10・200 ps冷却では、
構造ファイルとMD入力がQuloud v7.0.2の入力生成器で作ったものとバイト単位で一致しました。再実行した3件では、軌跡とRDFはファイル全体、
温度・体積・エンタルピーは全出力ステップの値が一致しました。Quloudの実画面での再実行と、本番環境との出力の照合は未確認です。

構造とポテンシャル
------------------

#. プロジェクトで「＋ 新規マテリアル」→「ファイルアップロード」を選び、
   :download:`Cu_conv_444.cif <structures/Cu_conv_444.cif>` を登録します。
   出典は\ `Materials Project の mp-30 <https://next-gen.materialsproject.org/materials/mp-30>`__\ です。
   原始胞を慣用胞（一辺3.57743 Å、4原子）に変換し、4×4×4に複製してあります。
   モデラーでCuが256原子、一辺14.30972 Åの立方体になっていることを確認します。
#. MishinらのCu用EAMポテンシャルとして\ `NIST IPRの Cu01.eam.alloy <https://www.ctcms.nist.gov/potentials/Download/2001--Mishin-Y-Mehl-M-J-Papaconstantopoulos-D-A-et-al--Cu-1/2/Cu01.eam.alloy>`__\ を取得します。
   ファイル名を保ったまま、次の手順でアップロードします。使った版はC. A. Beckerが2009年2月4日に変換したもので、SHA-256は以下です。

   .. code-block:: text

      5e374260448eea5c26de59432d75e702c1778cc6999d2527a789e5387ce9dc9e

画面の操作は\ `原子構造の登録 <https://manual.quloud-platform.quemix.com/source/jobs_and_models_atom.html>`__\ にあります。

Jobの登録と実行
---------------

同じMaterialで計算ソフト「LAMMPS」、計算機能「古典分子動力学」を選びます。
:numref:`tab-cuquench-fields` に共通の設定、 :numref:`tab-cuquench-schedule` に温度スケジュールの各行を示します。
目標圧力は全区間で0 barです。緩和時間は温度0.1 ps、圧力1 psです。
項目はマニュアルの\ `計算 Job の登録 <https://manual.quloud-platform.quemix.com/source/calculation.html>`__\ でも確認できます。

.. list-table:: LAMMPSの入力項目
   :name: tab-cuquench-fields
   :header-rows: 1
   :class: wrap-table
   :widths: 45 55

   * - 画面の項目
     - 指定する値
   * - 原子間ポテンシャル／原子間ポテンシャルファイル
     - ファイルアップロード／Cu01.eam.alloy
   * - 境界条件（a、b、c軸）／スーパーセル複製（a、b、c軸）
     - 全軸Periodic（周期）／256原子では各軸1、2048原子では各軸2
   * - タイムステップ／アンサンブル
     - 0.001 ps／NPT（等温等圧）
   * - 圧力異方性
     - 等方性 (iso)
   * - 追加で計算する物理量 (compute)
     - 動径分布関数 (rdf)。元素ペア欄は空欄
   * - 詳細設定の thermo_style
     - custom step etotal temp density vol press enthalpy
   * - thermo 出力間隔
     - 100（0.1 psごと）
   * - dump コマンド
     - 1 all atom 1000 QuloudJob.lammpstrj

.. list-table:: 温度スケジュールの入力。最終行以外ではその行の温度から次の行の温度へ移り、最終行ではその温度を保ちます
   :name: tab-cuquench-schedule
   :header-rows: 1
   :class: table-sm

   * - Job
     - 行
     - 温度 (K)
     - 圧力 (bar)
     - ステップ数
   * - 冷却
     - 1
     - 300
     - 0
     - 20000
   * - 冷却
     - 2
     - 2000
     - 0
     - 30000
   * - 冷却
     - 3
     - 2000
     - 0
     - 10000・50000・200000・1000000 のいずれか
   * - 冷却
     - 4
     - 300
     - 0
     - 20000
   * - 結晶参照
     - 1のみ
     - 300
     - 0
     - 20000

**256原子。** 配布CIFのまま、300 Kの結晶参照を1件登録します。冷却のJobは「行を追加」で4行にします。
3行目のステップ数を10000・50000・200000・1000000にすると、冷却時間が順に10・50・200・1000 psになります。
各冷却時間で初速度の種を345678・11111・22222・33333に変えて4件ずつ、結晶と合わせて計17件です。

**2048原子。** 同じ256原子のMaterialを選び、Jobの「スーパーセル複製」でa・b・c軸をすべて2にします。
モデラーでさらに複製する操作は不要です。結晶参照と10・50・200 ps冷却を、いずれも既定の種345678で登録します（計4件）。

**種の変更。** Quloud v7.0.3の画面で生成する初速度の乱数の種は345678に固定されています。
別の種のJobだけ、入力を直接編集します。
パラメータを保存した後、Statusが「Registered」のJobの「ファイル」で入力の ``in.QuloudJob`` を開き、次の行の ``345678`` だけを置き換えて保存します。

.. code-block:: text

   velocity all create 300.0 345678 dist gaussian

種を書き換えた後に「ジョブを編集」でパラメータを保存し直すと、入力が再生成され、種が345678に戻ります。
「Run Job」→ CPU区分 →「詳細設定を開く」で「MPIプロセス数」1、「スレッド数」1を指定します。
操作の詳細は\ `Jobの実行 <https://manual.quloud-platform.quemix.com/source/runjob.html>`__\ と\ `ファイルの表示・編集 <https://manual.quloud-platform.quemix.com/source/files.html>`__\ にあります。

手元での1件あたりの実行時間は :numref:`tab-cuquench-runtime` のとおりです。
冷却に加えて加熱と保持も含む値で、計算機や同時に動かすジョブの数で変わります。

.. list-table:: 1コアでのLAMMPSの実行時間（秒）。ログ末尾の Total wall time。256原子の冷却は4種の最小〜最大
   :name: tab-cuquench-runtime
   :header-rows: 1
   :class: table-sm

   * - 条件
     - 256原子
     - 2048原子
   * - 結晶参照
     - 22
     - 170
   * - 10 ps冷却
     - 59〜61
     - 512
   * - 50 ps冷却
     - 85〜86
     - 745
   * - 200 ps冷却
     - 183〜186
     - 1413
   * - 1000 ps冷却
     - 561〜705
     - 未計算

出力と解析
----------

Jobが終了したら出力ファイルの「一括ダウンロード」で各JobのZIPを同じフォルダに保存します。
こちらの計算で試す場合は、 :download:`21件の解析用出力（ZIP） <outputs.zip>` を一度展開します。
中のJob別ZIPはそのまま使えます。ZIPの代わりに、各Jobの出力を別々のサブディレクトリに展開しても解析できます。
原子数・冷却時間・種はファイル名に依存せず、ログから読み取ります。

* ``log.lammps`` の各 ``Step`` 表に瞬間の ``Temp`` （K）、``Volume`` （Å³/セル）、``Enthalpy`` （eV/セル）があります。
  最後の10 psの100標本（終端を含む）を平均し、体積とエンタルピーを原子数で割ります。
  エンタルピー差は「冷却後 − 同じ原子数の結晶」、体積差（%）は「冷却後の体積 ÷ 同じ原子数の結晶の体積 − 1」の100倍です。
* ``QuloudJob.gr`` は最終温度区間だけのRDFです。1ブロックは100ステップ（0.1 ps）の平均で、画面には最後の1ブロックが出ます。
  記事では変動を抑えるため、最後の100ブロックを平均しました。
* ``QuloudJob.lammpstrj`` には1 ps間隔の原子ID、分率座標、セル境界があります。
  CNAはこの軌跡で周期境界を含めて求めます。2000 KのMSDもこのファイルから求められます。
  IDごとに隣接フレーム間で最も近い周期像をつなぎ、各時刻のセル長と下端の座標で実座標に直します。
  この復元は、1保存間隔に分率座標の各成分が半周期を超えて動かないことを仮定します。
  画面の追加物理量の指定は温度スケジュールの最終区間だけに適用されるため、高温保持の変位はこの方法で得ます。

配布版には全21件のログと最終配置を残しました。256原子・種345678の4本では冷却中のCNAに使う配置も残し
（10・50 psは1 ps、200 psは4 ps、1000 psは20 ps間隔）、10 ps冷却のJobには初期配置と両保持区間の1 psごとの配置を含めました。
RDFは図に使う256原子・種345678の5件について最後の100ブロックだけを収録しました。
その他の配置・RDF、入力のコピー、ポテンシャル、ログと重複する標準出力は省いています。
200 ps・1000 ps冷却後のfcc+hcpの割合を最後の10 psで平均するには、各Jobの元の軌跡からこの区間の1 psごとの配置を読み取り、それぞれにCNAを行います。

:download:`解析スクリプト analyze_quench.py <analysis/analyze_quench.py>` を保存し、NumPyとMatplotlibを使えるPython 3.10以降で次を実行します。
以下は配布版を使う例です。自分のJobを使う場合は、最後のコマンドの ``jobs`` に実際の保存先を指定します。

.. code-block:: console

   python3 -m pip install numpy matplotlib
   python3 -m zipfile -e outputs.zip jobs
   python3 analyze_quench.py jobs --out results

``results/N256/summary.csv`` と ``results/N2048/summary.csv`` に各Jobの数値が出ます。 ``fcc`` と ``hcp`` は最終フレームの原子数、
``dH_meV_atom`` は結晶とのエンタルピー差、``dV_pct`` は結晶に対する体積の増加率です。
``largest_cluster`` はfccまたはhcpに判定された最近接原子のうち、最大の連結成分に属する原子数です。
``winding_axes`` はその成分の中で、隣接原子をたどって出発原子の別の周期像に到達できる方向を示します。

``results/cooling_time.png`` は全冷却Jobの3指標、``results/ranges.csv`` は原子数・冷却時間ごとの最小値と最大値です。
差を出すには同じ原子数の結晶参照も同じフォルダに入れます。
``N256`` には6図を作ります。温度履歴・構造断面・加熱とMSD・冷却過程・RDFには既定種を、エンタルピー差と局所構造の散布図には全種を使います。
``heating.csv`` は1 psごとの体積と実測温度、``motion.csv`` は各保持開始からのMSDです。
``cooling.csv`` は冷却時の目標温度・実測温度・エンタルピー・体積、``cooling_cna.csv`` は同じ過程のCNA、``rdf.csv`` は図に使った平均RDFです。
``summary.csv`` の ``wall_s`` が :numref:`tab-cuquench-runtime` の秒数に対応します。

照合する値
----------

:numref:`tab-cuquench-check` は種345678の手元の値です。
異なる計算機では丸めのわずかな違いが長い軌跡で増幅するため、最終フレームでfcc・hcpと判定される原子数は変わりえます。
Quloudで計算した結果と比べるときは、結晶参照（256原子）と200 ps冷却（256・2048原子）の3件を使います。
いずれも画面から作れます。まず結晶の値を確認し、次に同じ冷却時間でセルの大きさを変えた2件の原子あたりの値を比べます。

.. list-table:: 300 Kでの照合例。体積とエンタルピーは最後の10 psの平均、fccとhcpは終了時点
   :name: tab-cuquench-check
   :header-rows: 1
   :class: table-sm

   * - Job
     - 体積 (Å³/原子)
     - エンタルピー (eV/原子)
     - fcc
     - hcp
   * - 256原子の結晶参照
     - 11.975
     - −3.4624
     - 256
     - 0
   * - 256原子の200 ps冷却
     - 12.157
     - −3.4129
     - 46
     - 78
   * - 2048原子の200 ps冷却
     - 12.096
     - −3.4323
     - 1457
     - 137

固定した近接距離での分類には、熱振動の影響が入ります。スクリプトは3.00 Åと3.20 Åでも最終フレームを再判定します。
例えば256原子・種22222の200 ps冷却では、fccまたはhcpと判定されたのは、3.00、3.10、3.20 Åの順で195、178、75原子です。
同じ種の10 ps冷却では21、20、15原子です。冷却条件による差が見えても、百分率は判定距離とともに示す必要があります。

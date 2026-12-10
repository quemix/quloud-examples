========================
計算条件と再現手順
========================

:doc:`surface_energy` の5手法を再現できます。配布出力から始める場合は、次の3個のZIPと解析スクリプトをダウンロードし、 :numref:`{number}節 <cus-analysis>` へ進んでください。
Quloudで計算する場合は、手法ごとに平衡バルク1件と標準のスラブ3件を用意すると、3面の順位と平衡形状を比較できます。
記事の数値はすべて手元のDocker（QEのスラブの一部はAWS EC2のDocker）で計算しました。Quloudの実画面での再実行と、本番環境との出力の照合は未確認です。

配布出力と解析スクリプト
========================

* :download:`EAMの出力 <data/cu_eam_outputs.zip>` はバルク1件とスラブ51件です。計算ログ、開始時と最適化後の構造を収めています。
* :download:`QEの出力 <data/cu_qe_outputs.zip>` はバルク1件とスラブ21件です。各フォルダに入力のコピー、pw.xの出力、終了状態を収めています。
* :download:`MLIPの出力 <data/cu_mlip_outputs.zip>` はモデルごとにバルク1件とスラブ9件です。各ジョブの出力ディレクトリ直下のファイルを収めています。
* :download:`analyze_cu_surface.py <scripts/analyze_cu_surface.py>` は、各ジョブの格子とエネルギーから表と図を再生成します。

EAMのバルクと原子間ポテンシャル
================================

EAMは2026年11月に手元のDockerで、Quloud v7.0.2のモデラーと入力生成器、LAMMPS（22 Jul 2025 Update 4）を使って計算しました。
1 MPIプロセス・1スレッドで、1ジョブの所要時間はコンテナ起動を含めて2.23〜2.62秒でした。以下の画面の項目名はv7.0.3のものです。

出発構造の :download:`mp-30_conventional.cif <structures/mp-30_conventional.cif>` は、\ `Materials Projectのmp-30 <https://materialsproject.org/materials/mp-30>`__\ の取得構造を4原子の慣用胞に変換したものです。格子定数は3.57743067 Åです。

原子間ポテンシャルには、NIST Interatomic Potentials Repositoryの\ `Cu01.eam.alloy <https://www.ctcms.nist.gov/potentials/Download/2001--Mishin-Y-Mehl-M-J-Papaconstantopoulos-D-A-et-al--Cu-1/2/Cu01.eam.alloy>`__\ をダウンロードして使います。Mishinらの2001年のCu用EAMをC. A. Beckerが2009年にLAMMPS形式に変換した版です。ファイル名はそのまま使ってください。記事で使用したファイルのSHA-256は次の値です。

.. code-block:: text

   5e374260448eea5c26de59432d75e702c1778cc6999d2527a789e5387ce9dc9e

「ファイルアップロード」で慣用胞のCIFをMaterialとして登録し、「ジョブ作成」で計算ソフトをLAMMPS、計算機能を「構造最適化」にします。
:numref:`tab-cus-job` のバルクの値で登録し、「Run Job」→「詳細設定を開く」でMPIプロセス数を1にしてから「実行」を選びます。
登録と実行の操作はマニュアルの\ `原子構造の登録 <https://manual.quloud-platform.quemix.com/source/jobs_and_models_atom.html>`__\ 、\ `計算 Job の登録 <https://manual.quloud-platform.quemix.com/source/calculation.html>`__\ 、\ `Job の実行 <https://manual.quloud-platform.quemix.com/source/runjob.html>`__\ を参照してください。

.. list-table:: LAMMPS「構造最適化」の入力。記載のない項目は既定値。
   :name: tab-cus-job
   :align: center
   :class: wrap-table
   :header-rows: 1
   :widths: 49 26 25

   * - 設定する欄
     - バルク
     - スラブ
   * - 原子間ポテンシャル
     - ファイルアップロード
     - 同左
   * - 原子間ポテンシャルファイル
     - Cu01.eam.alloy
     - 同左
   * - 境界条件 (a軸・b軸・c軸)
     - すべてPeriodic（周期）
     - 同左
   * - スーパーセル複製 (a軸・b軸・c軸)
     - 1、1、1
     - 同左
   * - エネルギー収束閾値 (etol) ／力収束閾値 (ftol)
     - 0 ／ 1.0e-7 eV/Å
     - 同左
   * - 最大反復回数 (maxiter) ／最大エネルギー評価回数 (maxeval)
     - 1000 ／ 10000
     - 同左
   * - セル形状最適化 (box/relax)
     - 有効
     - **無効**
   * - 圧力異方性
     - 異方性 (aniso)
     - 表示なし
   * - 実行の詳細設定「MPIプロセス数」
     - 1
     - 1

終了後、Jobの「ファイル」で「出力ファイル」に切り替えます。 ``log.lammps`` の ``Stopping criterion = force tolerance`` を確認してください。
``Energy initial, next-to-last, final =`` の直下に並ぶ3つの値のうち、最後がセル全体のエネルギーです。
バルクでは−14.15999987 eVとなり、4で割ると−3.539999968 eV/原子です。最終構造の格子定数は約3.615 Åになります。

EAMのスラブと構造最適化
========================

標準の :download:`(111)のCIF <structures/Cu_111.cif>` 、 :download:`(100)のCIF <structures/Cu_100.cif>` 、 :download:`(110)のCIF <structures/Cu_110.cif>` をMaterialとして登録すると、緩和前の24原子から各面のジョブを作れます。
バルクから同じ構造を自分で作る場合は、次の手順を3方向で繰り返します。

1. バルクの最終構造の結果カードで「Materialとして保存」を選び、保存した4原子のMaterialをモデラーで開きます。「表面」を開き、「Miller index」の3欄に、対象とする面の指数を一つずつ入力します。(111) 面なら 1、1、1、(100) 面なら 1、0、0、(110) 面なら 1、1、0 です。
2. スラブサイズを6、真空サイズを4にし、「スラブを中央に」をオンにします。Orthogonal c slab、Pseudo H（上部・下部）、上下反転、プリミティブ、LLL reduce はオフです。「スラブを生成」で最初の候補を選び、「選択を確定」して面ごとに保存します。
3. 各スラブのMaterialからLAMMPS「構造最適化」を登録します。 :numref:`tab-cus-job` のスラブの列に従い、「セル形状最適化 (box/relax)」を無効にして、面積と真空を保ったまま原子を緩和します。詳細設定のMPIプロセス数を1にして実行します。

スラブサイズと真空サイズは結晶面の間隔を単位とする設定値です。実際の原子層数と長さを :numref:`tab-cus-slab` に示します。
(110) と (111) ではセルの第3軸が表面に対して傾くため、真空の幅は面に垂直な方向に測ります。
画面の位置はマニュアルの\ `モデリング <https://manual.quloud-platform.quemix.com/source/modeling.html>`__\ と\ `プロパティ <https://manual.quloud-platform.quemix.com/source/property.html>`__\ を参照してください。

.. list-table:: スラブサイズ6・真空サイズ4の初期構造。真空は最外層から隣の周期像の最外層までの距離。
   :name: tab-cus-slab
   :align: center
   :class: table-sm
   :header-rows: 1

   * - 面
     - 原子数
     - 原子層数
     - 真空 (Å)
   * - \(111)
     - 24
     - 6
     - 10.44
   * - \(100)
     - 24
     - 12
     - 16.27
   * - \(110)
     - 24
     - 12
     - 11.50

.. _cus-series:

EAMの層数・真空・格子の比較
===========================

:numref:`fig-cus-convergence` の丸印には、各面について平衡バルクから切ったスラブを使います。真空サイズを4に固定し、スラブサイズを1、2、3、4、5、6、8、10、12と変えます。
真空の比較にはスラブサイズを8に固定し、真空サイズ2、6、8の3件を各面に追加します。真空サイズ4の計算を両方で使います。

白抜き四角には、最適化する前の慣用胞（3.57743067 Å）をモデラーで開き、真空サイズ4、スラブサイズ2、4、6、8、12のスラブを各面で作ります。
スラブの最適化条件とバルク参照のエネルギーは丸印と同じです。これでバルク1件と各面17件、計52件になります。

QEのバルクとスラブ
==================

:download:`QEのバルクCIF <structures/QE_bulk.cif>` を「ファイルアップロード」で登録します。1原子のfcc原始胞です。
計算ソフトQuantum ESPRESSOの「格子定数最適化」で、 :numref:`tab-cus-qe-job` のバルク欄を設定します。Cuの擬ポテンシャルは一覧から ``Cu.pbe-dn-kjpaw_psl.1.0.0.UPF`` を選んでください。
最適化後の慣用格子定数は3.629867 Åです。参照エネルギーには、セルが決まった後の最後のSCFで得た −213.09682456 Ry/原子を使います。

.. list-table:: Quantum ESPRESSOの画面入力。スラブは8層・真空15 Åの標準条件。
   :name: tab-cus-qe-job
   :class: wrap-table
   :align: center
   :header-rows: 1
   :widths: 40 30 30

   * - 設定する欄
     - バルク
     - スラブ
   * - 計算機能
     - 格子定数最適化
     - 構造最適化
   * - スピン／荷電状態／交換相関汎関数
     - 非磁性／0／GGA-PBE
     - 同左
   * - 平面波／密度・ポテンシャルカットオフエネルギー (Ry)
     - 60／600
     - 同左
   * - 電子占有数スメアリング／スメアリング幅
     - Marzari-Vanderbilt（MV）／0.02 Ry
     - 同左
   * - k グリッド（a、b、c 軸）
     - 24、24、24
     - 18、18、1。(110) は18、13、1
   * - k グリッドオフセット／対称性利用
     - 全軸オフ／オン
     - 同左
   * - SCF 最大反復回数／SCF 収束閾値（エネルギー）
     - 100／1.0e-12 Ry
     - 同左
   * - 最適化最大ステップ数／力の収束閾値 (eV/Å)
     - 100／0.05
     - 100／0.01
   * - 目標圧力／応力の収束閾値 (GPa)
     - 0／0.01
     - セル固定

次に、平衡格子から切った8層の :download:`(111) <structures/QE_111_8L.cif>` 、 :download:`(100) <structures/QE_100_8L.cif>` 、 :download:`(110) <structures/QE_110_8L.cif>` のCIFを別々のMaterialとして登録します。いずれも面内原始セルで1層に1原子、c軸は面に垂直、向かい合う最外層間の初期距離は15 Åです。
モデラーの「表面」はスラブサイズと真空サイズを面間隔単位で指定します。原子層数と最外層間の真空幅を独立に指定する欄がないため、ここではCIFを使います。
各Materialで :numref:`tab-cus-qe-job` のスラブ欄を設定し、全原子を緩和します。力の閾値はpw.xの入力で ``forc_conv_thr = 0.00038893`` Ry/bohrになります。

収束を確かめる場合は :download:`4・6層の初期CIF <structures/QE_convergence_cifs.zip>` も展開します。各面につき4・6・8層（真空15 Å）を標準k点で計算し、6層だけ真空10・20 Åを追加します。
同じ6層・15 ÅのMaterialでk点を粗く、細かくした2件も実行します。(111) と (100) は12×12×1と24×24×1、(110) は12×8×1と24×17×1です。
3面各7件が ``bfgs converged`` で終わり、実行ログの ``band occupation check (bands-v1)`` も21件とも ``ok`` で末尾は0でした。

QE 7.5は本番用と同じ実行スクリプトを ``qegnu-local:latest`` で使いました。手元のPC（Intel Core Ultra 5 225U、WSL2のDocker、2 MPI）でバルク1件とスラブ7件を計算し、バルクは119秒、スラブは1,435〜20,298秒でした。手元の時間には並行して動かした他の計算の負荷も含まれます。
残るスラブ14件は同じイメージをAWS EC2のc7a.16xlarge（AMD EPYC 9R14）で実行しました。6層12件は4 MPIで719〜3,349秒、8層2件は6 MPIで2,019秒と3,124秒でした。
(100) の4層・15 Å・18×18×1を両方で実行したところ、手元の2 MPIとEC2の4 MPIで最終エネルギー（``Final energy``）の差は :math:`5\times10^{-10}` Ryでした。

MLIPのバルクとスラブ
====================

3モデルとも、まず4原子の慣用胞 ``mp-30_conventional.cif`` を使い、 :numref:`tab-cus-chg-job` または :numref:`tab-cus-ase-job` のバルク欄に従って格子を緩和します。
平衡格子定数はCHGNetで3.6169 Å、SevenNetで3.6231 Å、UMAで3.6153 Åです。各モデルで求めた格子とバルク1原子あたりのエネルギーを組にして使ってください。

.. list-table:: CHGNetの入力。計算ソフトはLAMMPS、計算機能は「構造最適化」。
   :name: tab-cus-chg-job
   :class: wrap-table
   :align: center
   :header-rows: 1
   :widths: 40 30 30

   * - 設定する欄
     - バルク
     - スラブ
   * - 原子間ポテンシャル
     - CHGNet（機械学習ポテンシャル）
     - 同左
   * - 境界条件／スーパーセル複製
     - 全軸Periodic／1、1、1
     - 同左
   * - エネルギー収束閾値 (etol)／力収束閾値 (ftol)
     - 0／1.0e-3 eV/Å
     - 同左
   * - 最大反復回数／最大エネルギー評価回数
     - 1000／10000
     - 10000／100000
   * - セル形状最適化／圧力異方性
     - 有効／異方性 (aniso)
     - 無効

CHGNetは ``lammps-chgnet-local`` の1プロセス・1スレッドで計算しました。使用した ``/opt/chgnet/chgnet.pt`` は本番SIFに同梱されたモデルと同一です。SHA-256は次の値です。

.. code-block:: text

   3b58e700ac771a79a269f88154d083b119c3bde0b78099a92f83a34faaff3697

.. list-table:: SevenNetとUMAの入力。機械学習MDのASE-MDを使用。
   :name: tab-cus-ase-job
   :class: wrap-table
   :align: center
   :header-rows: 1
   :widths: 40 30 30

   * - 設定する欄
     - バルク
     - スラブ
   * - 計算機能
     - 格子定数最適化
     - 構造最適化
   * - Pretrained-model プロバイダー／モデル名
     - SevenNet／7net-mf-ompa、またはfairchem／uma-s-1p1
     - 同左
   * - 力の収束閾値／最適化最大ステップ数
     - 0.01 eV/Å／500
     - 同左

SevenNetとUMAは ``asemd-local`` （ASE 3.30.0、sevenn 0.13.0、fairchem-core 2.22.0）を1 CPUで使いました。実行側がSevenNetには ``modal=mpa``、UMAには ``task_name=omat`` を指定します。
スラブには、MLIPの配布ZIP内のモデル別フォルダ（chgnet、7net、fairchem）から、求める面と層数の ``rsdft.atom`` を取り出します。
このファイルは緩和前のCIFです。拡張子を ``.cif`` にして各面をMaterialとして登録し、同じモデルのスラブ欄を設定します。3面の比較には8層、層数の確認には4・6層も使います。

ASEでは終了状態に加え、最終ステップで全原子に働く力のうち、最大のノルムが閾値未満かを確認します。
CHGNetでは ``log.lammps`` の停止理由を読みます。配布した (100) の4層だけは ``linesearch alpha is zero`` で停止し、力の閾値に達していません。解析表には終了理由を残し、代表値には力が収束した8層を使います。

手元のPCで各ジョブに1 CPUを割り当て、他の計算と並行して実行しました。スラブ1件にかかった時間はCHGNetで約2〜7秒、SevenNetで約14〜26秒、UMAで約188〜362秒でした。最適化そのものはどのジョブも数秒で、時間の大半はモデルの読み込みと準備（UMAではコンパイル）に使われました。

.. _cus-analysis:

出力のダウンロードと解析
========================

配布した3個の出力ZIPを展開せずに同じフォルダ（例： ``downloads`` ）に入れ、スクリプトをその外に置きます。
自分の計算結果を使う場合は、各Jobの「ファイル」→「出力ファイル」→「一括ダウンロード」で取得したZIPを同じフォルダに集めます。Job名とZIP名は任意です。
Python 3.10以降、NumPy、Matplotlibを使って実行してください。

.. code-block:: bash

   python3 analyze_cu_surface.py downloads --out figures

LAMMPSでは計算ログと構造、QEではpw.xの入力と出力、ASEでは ``ase.in`` と ``QuloudJob.traj`` を読みます。ASE軌跡の最終フレームにあるエネルギーと力を直接読むため、解析時のASEのインストールは不要です。
出力先の ``figures`` には本文のPNG 5枚と次のCSVができます。

* ``bulk.csv`` は各手法の平衡格子定数と1原子あたりのエネルギーです。
* ``job_inputs.csv`` はバルクとスラブで使用した入力条件です。QEはpw.xの単位で出力します。
* ``surface_energies.csv`` は1スラブ1行です。 :numref:`tab-cus-energy` と :numref:`tab-cus-slab` はEAMの ``at_bulk_a=True`` 、 ``slab_size=6`` 、 ``vacuum_size=4`` の3行に対応します。面積、真空の初期幅、表面エネルギーはそれぞれ ``area_A2`` 、 ``initial_gap_A`` 、 ``gamma_J_m2`` です。
* ``qe_convergence.csv`` の各列は :numref:`tab-cus-qe-conv` の条件変更に対応します。
* ``comparison.csv`` には :numref:`tab-cus-literature` の自計算5行、{110} が消える境目と余裕、3面族の面積率が入ります。原典から引用した文献のPBEとNISTの値は、出典を付けて ``references.csv`` に出力します。

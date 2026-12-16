========================
計算条件と再現手順
========================

:doc:`hydrogen_evolution` の表と図を再現できます。配布出力から始める場合は、 :numref:`{number}節 <cat-downloads>` のZIPと解析スクリプトをダウンロードし、 :numref:`{number}節 <cat-analysis>` へ進んでください。
Quloudで計算する場合は、金属ごとにバルク1件、清浄なスラブ1件、Hを置いたスラブ3件と、最も安定なサイトのフォノン1件を用意し、H₂の2件（構造最適化とフォノン）を全金属で共有します。Ptでは、近似の確かめに金属原子も動かすフォノンを1件足します（合わせて51件）。汎関数を替えた確かめ（ :numref:`{number}節 <cat-rpbe>` ）は、Pt、Cu、Niの3種で、別に計12件です。

記事の数値はすべて、AWS EC2のc7a.16xlarge（AMD EPYC 9R14）上のDockerで、Quloudと同じQuantum ESPRESSO 7.5のイメージを使って計算しました。入力ファイルはQuloudの入力生成器で作り、一部の行を書き足しています（ :numref:`{number}節 <cat-edits>` 、 :numref:`{number}節 <cat-phonon>` 、 :numref:`{number}節 <cat-rpbe>` ）。
Quloudの実画面での再実行と、本番環境との出力の照合は未確認です。

.. _cat-downloads:

配布出力と解析スクリプト
========================

* :download:`構造ファイル <structures/her_structures.zip>` は、アップロード用のCIF 50個です。バルク8個（ ``Pt_bulk.cif`` など）、H₂（ ``H2.cif`` ）、清浄なスラブ8個（ ``Pt111_clean.cif`` など）、Hを置いたスラブ24個（ ``Pt111_H_fcc.cif`` など）と、汎関数を替えた確かめ用の9個（名前の末尾が ``_RPBE`` ）を収めています。
* :download:`バルクとH₂の出力 <data/her_bulk_h2.zip>` は9件、 :download:`スラブの出力 <data/her_slabs.zip>` は32件、 :download:`フォノンの出力 <data/her_phonons.zip>` は10件です。各フォルダに入力のコピー ``QuloudJob.scf.in`` 、pw.xの出力 ``QuloudJob.scf.out`` 、終了状態 ``QuloudJob.exit_status.json`` を収めています。フォノンのフォルダには、さらにph.xの入力 ``QuloudJob.ph.in`` と出力 ``ph.out`` 、力の定数を含む ``QuloudJob.dyn1`` があります。
* :download:`汎関数を替えた確かめの出力 <data/her_rpbe.zip>` は12件です（ :numref:`{number}節 <cat-rpbe>` ）。
* :download:`her_analysis.py <scripts/her_analysis.py>` は、出力から記事の表と図を作り直します。

.. _cat-structures:

構造の登録
==========

構造ファイルのZIPを展開し、使うCIFを「ファイルアップロード」でMaterialとして登録します。
バルクのCIFは1原子のfcc原始胞で、格子定数は最適化の出発値（Pt 3.92、Pd 3.89、Ni 3.52、Rh 3.80、Ir 3.84、Cu 3.61、Au 4.08、Ag 4.09 Å）です。
スラブのCIFは、記事で求めた格子定数（ :numref:`tab-her-lattice` の計算値）から切り出した2×2・4層・真空15 Åの板で、Hを置いたものは置いた直後の位置です。

CIFの原子の並びは、QuloudがMaterialを保存するときの順番（元素ごとにまとめ、電気陰性度の小さい元素から）にそろえています。そのため、CIFの原子の順番は、モデラーの原子の一覧の番号とも、Quantum ESPRESSOの入力ファイルの原子の順番とも一致します。この番号は、フォノンで動かすHの指定に使います（ :numref:`{number}節 <cat-phonon>` ）。
Hの番号は、Pt、Pd、Rh、Ir、Auのスラブでは1、Ni、Cu、Agのスラブでは17です。
登録の操作はマニュアルの\ `原子構造の登録 <https://manual.quloud-platform.quemix.com/source/jobs_and_models_atom.html>`__\ を参照してください。

.. _cat-jobs:

構造最適化のジョブ
==================

計算ソフトをQuantum ESPRESSOにして、 :numref:`tab-cat-job` の値でジョブを登録します。
スラブでは「原子ごとの拘束条件」の「拘束条件を設定」で、zの小さい8原子（下の2層）の「固定する軸」をx、y、zのすべてにします。CIFでは、z座標が小さい順に並んでいるわけではないので、モデラーの一覧で座標を見て選んでください。
登録と実行の操作はマニュアルの\ `計算 Job の登録 <https://manual.quloud-platform.quemix.com/source/calculation.html>`__\ と\ `Job の実行 <https://manual.quloud-platform.quemix.com/source/runjob.html>`__\ を参照してください。

.. list-table:: Quantum ESPRESSOの画面入力。記載のない項目は既定値。
   :name: tab-cat-job
   :class: wrap-table
   :align: center
   :header-rows: 1
   :widths: 34 22 18 26

   * - 設定する欄
     - バルク
     - H₂
     - スラブ
   * - 計算機能
     - 格子定数最適化
     - 構造最適化
     - 構造最適化
   * - スピン／荷電状態／交換相関汎関数
     - 非磁性／0／GGA-PBE。Niは「コリニア磁性」で「Niの初期スピン（starting_magnetization）」0.5
     - 非磁性／0／GGA-PBE
     - バルクと同じ。Niのスラブでは「Hの初期スピン」0
   * - 平面波／密度・ポテンシャルカットオフエネルギー (Ry)
     - 70／700
     - 同左
     - 同左
   * - 電子占有数スメアリング／スメアリング幅
     - Marzari-Vanderbilt（MV）／0.02 Ry
     - 同左
     - 同左
   * - k グリッド（a、b、c 軸）
     - 16、16、16
     - 1、1、1
     - 8、8、1
   * - k グリッドオフセット／対称性利用
     - 全軸オフ／オン
     - 全軸オフ／オン
     - 全軸オフ／清浄なスラブはオフ、Hを置いたスラブはオン
   * - SCF 最大反復回数／SCF 収束閾値（エネルギー）
     - 100／1.0e-8 Ry
     - 同左
     - 同左
   * - 最適化最大ステップ数／力の収束閾値 (eV/Å)
     - 200／0.01
     - 同左
     - 同左
   * - 目標圧力／応力の収束閾値 (GPa)
     - 0／0.01
     - セル固定
     - セル固定

清浄なスラブだけ「対称性利用」をオフにするのは、下の2層を固定すると板の上下の対称性が緩和の途中で崩れ、Quantum ESPRESSOが対称性の検査で止まるためです。Hを置いたスラブは初めから上下の対称性がないので止まりません。Pt＋H(fcc) を両方の設定で緩和すると、全エネルギーは1e-8 Ryまで一致しました。

.. _cat-edits:

入力ファイルに書き足す行
------------------------

NiとRhの一部のスラブは、既定の設定ではSCFが収束しません。Niの清浄なスラブでは誤差が振動したまま磁化が0に崩れ、Rhの清浄なスラブでは最大反復回数に達しました。
画面に電子の混合の割合の項目はないので、ジョブを登録したあと、実行する前に入力ファイル ``QuloudJob.scf.in`` を編集し、 ``&electrons`` の中に次の1行を足します。
対象は、Niの清浄なスラブとHを置いた3件、Rhの清浄なスラブとtopの、合わせて6件です。

.. code-block:: text

   mixing_beta = 0.2

SCFが最大反復回数までに収束しないと、pw.xは計算を止めますが、終了コードは0のままです。
Quloud v7.0.3の実行スクリプトは、出力に ``convergence NOT achieved`` があるとジョブを失敗にします。
記事の計算に使った実行環境にはこの判定が無く、Rhの清浄なスラブを既定の設定で計算したときは、終了状態が成功と記録されました。
:numref:`{number}節 <cat-analysis>` の解析スクリプトも、出力に ``convergence NOT achieved`` があるジョブを見つけると、理由を表示して止まります。

.. _cat-phonon:

フォノンのジョブ
================

最も安定なサイト（Irはtop、ほかの7種はfcc）のHと、H₂の振動数を求めます。
構造最適化のジョブの結果にある「最終構造」のカードで「Materialとして保存」を選び、保存した構造でワークフロー「フォノン状態密度」のジョブを登録します。
このワークフローは、構造最適化、ph.x、q2r.x、matdyn.xの順に実行します。最初の構造最適化は、最終構造から始めるのでほとんど動きません。

構造最適化の欄は :numref:`tab-cat-job` の各系（スラブまたはH₂）と同じにします。スラブの場合だけ、「原子ごとの拘束条件」で下の2層を固定します。
フォノンの「q点グリッド（a方向）」から「q点グリッド（c方向）」はすべて1、「フォノン収束閾値」は既定の1.0e-14、matdynの「q点グリッド」もすべて1にします。

画面にない設定として、ジョブを登録したあと、実行する前に入力ファイル ``QuloudJob.ph.in`` を次のように編集します。Pt＋H(fcc) の例です。

.. code-block:: text

   &inputph
    alpha_mix(1) = 0.1
    nat_todo = 1
    tr2_ph = 1.00e-14
    prefix = 'QuloudJob'
    outdir = './work'
    recover = .false.
    ldisp = .true.
    nq1 = 1, nq2 = 1, nq3 = 1
    fildyn = 'QuloudJob.dyn'
   /
   1

* ``alpha_mix(1) = 0.1`` は、ph.xの自己無撞着計算で、新しい応答を混ぜる割合です。既定の0.7では、スラブの計算が収束しませんでした（Pt＋H(fcc) で34分たっても最初の既約表現が収束しなかった）。0.1と0.3で、 :math:`\Delta E_\mathrm{ZPE}` の差は0.00014 eVでした。
* ``nat_todo = 1`` と、 ``/`` の次の行の番号で、動かす原子をHの1個だけにします。番号は ``QuloudJob.scf.in`` の ``ATOMIC_POSITIONS`` の何番目の原子がHかで、 :numref:`{number}節 <cat-structures>` のとおり金属によって1か17です。保存した最終構造で並びが変わっていないか、入力ファイルで確かめてから書いてください。
* Niのフォノンでは、 ``QuloudJob.scf.in`` の ``&electrons`` にも ``mixing_beta = 0.2`` を足します。
* H₂では ``QuloudJob.ph.in`` を編集しません。全原子を動かす確かめの計算（Pt＋H(fcc)）では ``alpha_mix(1) = 0.1`` だけを足します。

記事の計算では、AgとNiのフォノンのジョブで、Quantum ESPRESSOが構造の対称性を見つけられませんでした。最終構造をCIFにして読み直すときに、座標の一部だけが丸められて、最大で約0.002 Åずれたためと見られます。
対称性を使えないと計算は数倍長くなります。結果への影響は、本来は等しい面に平行な2つの振動数が、最大で7.7 cm⁻¹（Ag。Niは1 cm⁻¹）食い違う程度で、 :math:`\Delta E_\mathrm{ZPE}` は0.0005 eV未満しか変わりません。

.. _cat-rpbe:

汎関数を替えた確かめ
====================

:numref:`tab-her-rpbe` の RPBE の値は、Pt、Cu、Ni について、バルク、清浄なスラブ、H を fcc に置いたスラブを、汎関数だけを替えて計算し直したものです。H₂ も RPBE で計算し直します。
使うCIFは、構造ファイルのZIPにある金属ごとの3個（Ptでは ``Pt_bulk_RPBE.cif`` 、 ``Pt111_clean_RPBE.cif`` 、 ``Pt111_H_fcc_RPBE.cif`` ）と ``H2.cif`` です。バルクのCIFの格子定数は PBE で求めた値で、そこから RPBE で最適化し直します。スラブのCIFは、RPBE で求めた格子定数から切り出しています。

Quloudの画面で選べる交換相関汎関数に RPBE はありません。画面では :numref:`tab-cat-job` と同じ値（GGA-PBE）でジョブを登録し、実行する前に入力ファイル ``QuloudJob.scf.in`` の ``&system`` の中に次の1行を足します。
Ni のスラブには、 :numref:`{number}節 <cat-edits>` の ``mixing_beta = 0.2`` も足します。

.. code-block:: text

   input_dft = 'RPBE'

Ni のスピン分極なしの2件（ :numref:`{number}節 <her-functional>` で論文の値と比べたもの）は、「スピン」を「非磁性」にして、スピン分極ありと同じ ``Ni111_clean_RPBE.cif`` と ``Ni111_H_fcc_RPBE.cif`` で登録します。 ``mixing_beta = 0.2`` はこちらにも足します。

擬ポテンシャルは PBE で作られたもののままです。Quantum ESPRESSO は、入力の汎関数を優先する旨を出力に書いて計算を続けます。
出力の ``Exchange-correlation=`` の行が ``RPBE`` 、次の行の番号の組が ``( 1 4 44 4 0 0 0)`` になっていれば、RPBE で計算されています。名前の似た revPBE は別の汎関数です。

解析スクリプトは、この番号の組から汎関数を見分けます。PBE の出力と RPBE の出力を同じフォルダに置いても、記事の PBE の表は PBE の出力だけから作られます。

.. _cat-time:

計算時間
========

各ジョブは :numref:`tab-cat-time` のMPIプロセス数で、ほかのジョブと並行して実行しました。並行して動かした他のジョブの負荷も時間に含まれます。

.. list-table:: EC2での計算時間。スラブとフォノンは2〜4件を同時に実行。
   :name: tab-cat-time
   :align: center
   :header-rows: 1
   :widths: 40 16 44

   * - ジョブ
     - MPI
     - 時間
   * - バルク、H₂の構造最適化
     - 8
     - 各1分以内
   * - 清浄なスラブ
     - 16
     - 38〜85分（mixing_betaを変えたNiとRhは149分と106分）
   * - Hを置いたスラブ
     - 16
     - 27〜86分
   * - H₂のフォノン
     - 8
     - 7分
   * - Hだけを動かすフォノン
     - 16
     - 21〜51分（対称性を使えなかったAgは145分、Niは8時間42分）
   * - 全原子を動かすフォノン（Pt＋H(fcc)）
     - 48
     - 4時間49分
   * - RPBE のバルク、H₂
     - 8
     - 各1分以内
   * - RPBE のスラブ（Pt、Cu）
     - 16
     - 34〜76分
   * - RPBE のスラブ（Ni、スピン分極あり）
     - 16
     - 67分と129分
   * - RPBE のスラブ（Ni、スピン分極なし）
     - 32
     - 21分と43分

.. _cat-checks:

計算条件の確かめ
================

記事の条件は、Pt(111)＋H(fcc) の :math:`\Delta E_\mathrm{H}` などで事前に確かめて決めました。これらの計算の出力は配布物に含めていません。

* カットオフを50〜80 Ryで変えたとき、 :math:`\Delta E_\mathrm{H}` の変化は0.0006 eV以内でした。バルクの格子定数は、70 Ryと90 Ryの差が8種とも0.002 Å以下でした。
* k点を6×6×1〜12×12×1で変えたとき、8×8×1との :math:`\Delta E_\mathrm{H}` の差は0.003 eV以下でした。
* 層の数を3、5にしたときの4層との :math:`\Delta E_\mathrm{H}` の差は0.004 eV以下、真空を10 Å、20 Åにしたときの15 Åとの差は0.0001 eV未満でした。
* 片面だけにHを置くと板の上下で電位がずれます。この効果を打ち消す補正（双極子補正）を入れても、 :math:`\Delta E_\mathrm{H}` は0.00004 eVしか変わりませんでした。
* Ptの擬ポテンシャルを、内殻に近い電子も価電子として扱うものに替えても、 :math:`\Delta E_\mathrm{H}` の差は0.0005 eV以下でした。

.. _cat-analysis:

解析スクリプト
==============

Quloudで計算した場合は、各ジョブの詳細画面の「ファイル」で「出力ファイル」に切り替え、「一括ダウンロード」でZIPを取得します。
ZIP（または展開したフォルダ）を1つのフォルダ（例： ``downloads`` ）に集め、次のように実行します。ZIPの名前とジョブ名は任意です。

.. code-block:: bash

   python3 her_analysis.py downloads her_results

スクリプトはPython 3、NumPy、Matplotlibで動作します。2つ目の引数の出力先のフォルダ（例： ``her_results`` ）に、次のファイルを書きます。

.. list-table:: 解析スクリプトの出力
   :name: tab-cat-outputs
   :align: center
   :header-rows: 1
   :widths: 32 68

   * - ファイル
     - 内容
   * - ``delta_e_h.csv``
     - Hを置いたスラブごとの金属、緩和後のサイト、 :math:`\Delta E_\mathrm{H}` （eV）。 :numref:`fig-her-de` の値
   * - ``delta_g_h.csv``
     - フォノンのジョブごとのHの振動数、 :math:`\Delta E_\mathrm{H}` 、 :math:`\Delta E_\mathrm{ZPE}` 、 :math:`-T\Delta S` 、 :math:`\Delta G_\mathrm{H}` （eV）。 ``displaced`` 列は、Hだけを動かした計算が ``H`` 、全原子を動かした計算が ``all`` 。 :numref:`tab-her-dg` の値
   * - ``lattice_constants.csv``
     - バルクの格子定数と、比較に使った実験値と全電子法のPBEの値（ :numref:`tab-her-lattice` ）
   * - ``delta_e_h_sites.png``
     - :numref:`fig-her-de`
   * - ``pt111_sites.png``
     - :numref:`fig-her-sites`
   * - ``volcano.png``
     - :numref:`fig-her-volcano` 。交換電流と論文の計算値は、スクリプトに書き写した Nørskov らの Table I の値
   * - ``functional_comparison.csv``
     - RPBE の出力があるときだけ書きます。金属ごとの格子定数と fcc の :math:`\Delta E_\mathrm{H}` を、PBE、RPBE、Nørskov らの値で並べた表（ :numref:`tab-her-rpbe` ）。Ni のスピン分極なしの値は ``delta_e_h_rpbe_nospin_eV`` 列

スクリプトは、ファイル名ではなく出力の中身でジョブを見分けます。
格子を緩和した1原子の金属がバルク、金属を含まないものがH₂、それ以外がスラブです。吸着サイトは、緩和後のHの直下に、許容距離内で金属原子があるかを調べ、その原子が属する層から判定します。該当する原子がなければ、スクリプトは ``bridge`` と分類します。
``QuloudJob.dyn1`` があればフォノンのジョブとして扱い、金属どうしの力の定数がすべて0ならHだけを動かした計算と判定します。
SCFが収束していないジョブ、構造最適化が収束していないジョブ、同じ金属の清浄なスラブが2件あるときは、理由を表示して止まります。
バルクの格子定数の最適化が数値の精度の限界で止まった場合（Quantum ESPRESSOが ``bfgs failed`` を出す）は、最後の圧力が1 kbar以下なら読み込みます。記事のNiとIrのバルクがこれに当たり、最後の圧力は0.55 kbarと0.19 kbarでした。

# Circuitos: manifiesto de fuentes abiertas (dónde encontrar los ejercicios que no están en este repositorio)

Fecha: 2026-11-15. Los PDF **no se versionan** (la licencia de las fuentes, CC BY-NC-SA 4.0, obliga a conservar atribución y misma licencia, y el repositorio es MIT; además pesan decenas de MB). Este documento permite **reconstruir la misma copia sin depender de ningún PC**: dónde descargar y la huella SHA-256 con la que se comprobó.

## Cómo recuperarlos

- **MIT OpenCourseWare**: cada curso ofrece un zip oficial en `<URL del curso><N.NNN-term-year>.zip` (p. ej. `https://ocw.mit.edu/courses/6-003-signals-and-systems-fall-2011/6.003-fall-2011.zip`; las URL exactas están en la tabla de abajo). **Ojo:** `<URL del curso>download/` devuelve la página HTML del curso, no el zip (una versión anterior de este manifiesto lo decía mal). El zip trae `content_map.json` y `static_resources/`; los PDF son los de `static_resources/` (los nombres con prefijo de 32 hex son los de OCW).
- **TU Delft OCW**: PDF sueltos en `https://ocw.tudelft.nl/wp-content/uploads/<nombre>`. La plataforma anuncia su sustitución a finales de 2026: si falla, buscar el mismo nombre en archive.org (no comprobado).
- **Verificación automática**: `python tools/verify_ocw_manifest.py <dir_fuera_del_repo>` descarga todo (~280 MB) y compara las 82 huellas. `tests/test_circuits_ocw_manifiesto.py` solo comprueba la coherencia del documento, sin red.
- **Última verificación contra descarga real (2026-11-15, desde un contenedor limpio sin copia previa)**: 76/76 PDF de MIT (extraídos de los 6 zips) y 6/6 de TU Delft coinciden con la huella: 82/82. Si MIT republica un curso, las huellas pueden dejar de coincidir.
- Comprobar con `sha256sum`: si la huella no coincide, OCW ha publicado otra versión y las cifras de los tests deben revisarse.

## Cursos

| Curso | URL |
|---|---|
| 6.003 Signals and Systems (otoño 2011) | https://ocw.mit.edu/courses/6-003-signals-and-systems-fall-2011/ — zip: https://ocw.mit.edu/courses/6-003-signals-and-systems-fall-2011/6.003-fall-2011.zip |
| 6.012 (otoño 2009; incluye exámenes S06, S08) | https://ocw.mit.edu/courses/6-012-microelectronic-devices-and-circuits-fall-2009/ — zip: https://ocw.mit.edu/courses/6-012-microelectronic-devices-and-circuits-fall-2009/6.012-fall-2009.zip |
| 6.012 (otoño 2005) | https://ocw.mit.edu/courses/6-012-microelectronic-devices-and-circuits-fall-2005/ — zip: https://ocw.mit.edu/courses/6-012-microelectronic-devices-and-circuits-fall-2005/6.012-fall-2005.zip |
| 6.013 Electromagnetics and Applications (primavera 2009) | https://ocw.mit.edu/courses/6-013-electromagnetics-and-applications-spring-2009/ — zip: https://ocw.mit.edu/courses/6-013-electromagnetics-and-applications-spring-2009/6.013-spring-2009.zip |
| 6.101 Introductory Analog Electronics Laboratory (primavera 2007) | https://ocw.mit.edu/courses/6-101-introductory-analog-electronics-laboratory-spring-2007/ — zip: https://ocw.mit.edu/courses/6-101-introductory-analog-electronics-laboratory-spring-2007/6.101-spring-2007.zip |
| 6.622 Power Electronics (primavera 2023) | https://ocw.mit.edu/courses/6-622-power-electronics-spring-2023/ — zip: https://ocw.mit.edu/courses/6-622-power-electronics-spring-2023/6.622-spring-2023.zip |
| TU Delft ET4119 / ET4252 / ET8017 | https://ocw.tudelft.nl/course-exercises/electronic-power-conversion-exercises/ (PDF en `https://ocw.tudelft.nl/wp-content/uploads/`) |

## Soluciones y respuestas descargadas (82 PDF con «sol», «soln» o «answers» en el nombre)

Estado = lo que cubren hoy los tests de `tests/test_circuits_mit_ocw_*.py` y `tests/test_circuits_tudelft_et4119.py`. «sin usar» = pendiente. Las soluciones manuscritas están escaneadas y requieren OCR o lectura manual.

| Ruta dentro de la copia | Estado | SHA-256 |
|---|---|---|
| `6-003-fall-2011/static_resources/033f0c06f1ca1db0d808779fba9b5c47_MIT6_003F11_S10q1_sol.pdf` | parcial: P1, P2(a) | `6f169147fd8289d468a6de5402b75422e3086855cc98290f58461b2a13d5ab33` |
| `6-003-fall-2011/static_resources/0e46a5f2bb08ececade605a10b342993_MIT6_003F11_F09q3_sol.pdf` | parcial: P1, P2 | `26d2751e0025b1c585198bdc3fe458aa7c5496b9398073828908bad374b68fdd` |
| `6-003-fall-2011/static_resources/1a4befbe23d4bac95a72abf391d5b30f_MIT6_003F11_sol03.pdf` | parcial: P1, P2, P3(a)(b) | `49d2a9f044406be7918e24b62be784a780a8ae1a012f20b1e4d0573c5660da0c` |
| `6-003-fall-2011/static_resources/1cf2dc10118f377f5a1891316cf3bf70_MIT6_003F11_sol08.pdf` | parcial: P1(a)-(d) | `33ab5136fde42b5e682a10047399327657e66b8652cd02503d48a1b5e3e3440a` |
| `6-003-fall-2011/static_resources/37fde2bff62fede1b8315a45901428fc_MIT6_003F11_S10final_sol.pdf` | parcial: P2 (polos) | `46a684886a5986c43e1d605c8b28200b887d168188dfa8ce4ec25d5d0cc8da4d` |
| `6-003-fall-2011/static_resources/3cc304b779ed9de799d7fbac39bbed4e_MIT6_003F11_sol14.pdf` | revisado, no probado (senales neuronales con graficos) | `7d638f4bfa95fe1b9b93fdb9dcb44fc8406ea172b098192b25cc55b9273e0ded` |
| `6-003-fall-2011/static_resources/3f4e6d962f74becf9c837714818f9ac0_MIT6_003F11_F09q2_sol.pdf` | revisado, no probado (figuras y seleccion) | `346e4c6b2d5e05aa102caf8df0128ad48cf8673cc1f49e36ff8a13b6f3af780d` |
| `6-003-fall-2011/static_resources/4cfb736bf5e49959777fbb3b616fb2d8_MIT6_003F11_F09final_sol.pdf` | parcial: P1(a) | `98095745f795e69db2a394a3d2c405b2c87e02c38b67a575784416179cb6c4b4` |
| `6-003-fall-2011/static_resources/4f611fd81a6462284323410e91c7c1e8_MIT6_003F11_sol09.pdf` | usado: HW9 P5 | `dc26b4680a2393d0aa7b8488492781d3da205fdc7eefac03f1106bc68e12c9c8` |
| `6-003-fall-2011/static_resources/5271fc8ca12981d543e48a085fcf8e7b_MIT6_003F11_sol06.pdf` | parcial: P2, P3, P4, P5 | `fd5449403a520c15be5558dd9c2ab69a311d02a874884239a97068cab40cb6aa` |
| `6-003-fall-2011/static_resources/5ac70c138e66d61a4b3747e58ad16112_MIT6_003F11_sol01.pdf` | parcial: P1, P2, P3, P4(c), P6 (6.003 ampliacion) | `5ad3ebaba12447f7da1980db214f96d2793d393b6ba6de3cf22194fd871fc65d` |
| `6-003-fall-2011/static_resources/5b588ef1ebdda0741f23c79f39da6d1f_MIT6_003F11_sol04.pdf` | usado: HW4 P6 (P4 Laplace sin codificar) | `d5572dd1e1079ca017e09d0d4ca0c91a8fbfdfde97ff91cc1033d46c4114084d` |
| `6-003-fall-2011/static_resources/65e858c21837a32166b9686e89c4d411_MIT6_003F11_q1_sol.pdf` | parcial: P1 | `43c4af7d4d01faf0fea12981da708f6ac4bc7a1a4baf3f6432a799fcc26b5517` |
| `6-003-fall-2011/static_resources/7333517e0986ba7c87ca09fa1ceeaaff_MIT6_003F11_sol02.pdf` | revisado, no probado (ecuaciones ilegibles en el texto; requiere lectura de imagen) | `9b9efd5a3b7a15a4a6b263a49b622b2ca6d7384efeb57c17dd51adc52199ce25` |
| `6-003-fall-2011/static_resources/77289da7fc0a145397fa2bf6bffe5223_MIT6_003F11_sol07.pdf` | usado: HW7 P3 | `15e7fd4fc7303bff2bcebe30654be9f5263c45680959a0957329088f7e0b179b` |
| `6-003-fall-2011/static_resources/7a9202a622ab3e7228a86d351bf3ab63_MIT6_003F11_sol05.pdf` | parcial: P1, P2 | `679f5b1abdb590a1503d35558a75f46148ef91d6d2a1ef1c687280cc468e7b8d` |
| `6-003-fall-2011/static_resources/9551c088baa669946cf9213f033ee954_MIT6_003F11_sol12.pdf` | parcial: P2 | `7b37936dd45fe61515e48609fb3274198f38f4d85af69efdd120ad25afbd98ac` |
| `6-003-fall-2011/static_resources/978f21ea70380903019cfa97875c20b7_MIT6_003F11_sol13.pdf` | revisado, no probado (muestreo con espectros en figuras) | `e8e914c397fcae83bf84ea28dc865e9f80622db971888f30e7143b7406029539` |
| `6-003-fall-2011/static_resources/9b3be4e48a6c7c4e6f8a0844def67650_MIT6_003F11_F09q1_sol.pdf` | revisado, no probado (figuras y casillas) | `d45aa71444141e0148b1572a34371ed4d1cc6242ea74ffea4f98d22e2b665a35` |
| `6-003-fall-2011/static_resources/9c2f69fc6b30958c1f50b5a5357e02c8_MIT6_003F11_S10q2_sol.pdf` | revisado, no probado (figuras) | `5c034831db217f4e67f36db238142edd8e4237cfd87ef392e915800ca8c7dbdf` |
| `6-003-fall-2011/static_resources/aa172db862363cd58b2710944a926f5a_MIT6_003F11_final_sol.pdf` | revisado, no probado (solo ojeado: diagramas y respuestas graficas) | `57b8e01a6de82425e1bca6f94b3b51bd798244492e23b3d3580c84a9e9ccc1da` |
| `6-003-fall-2011/static_resources/ae6f417a2310e54f4fceef3ac20ceeec_MIT6_003F11_q2_sol.pdf` | parcial: P1 | `4c99d166c01639b2ab2dbec833a4c71975028918e2c6ed21d7334b52da05088f` |
| `6-003-fall-2011/static_resources/d02717e8c8022c72f14657fc47acd2e5_MIT6_003F11_sol10.pdf` | revisado, no probado (series de Fourier DT con figuras) | `5743fee67ede5de4ebef2eb327c00a94b4301c8e2bd0eb83781e9ab641a775a5` |
| `6-003-fall-2011/static_resources/e564b9aaf03bc4fcea7a0273b8028966_MIT6_003F11_sol11.pdf` | parcial: identidad blur/deblur (sin imagenes) | `f32eb5d0e34364a5871165af084eaa3e65ea53dd897b664ea765a4b6a7ae9fc4` |
| `6-003-fall-2011/static_resources/f6e689b56d3b8d60cb332a73b1667461_MIT6_003F11_q3_sol.pdf` | parcial: P1 | `0cdebc6d8673f3d57ffad288b568a0b327029c64986cc736290234de912444f8` |
| `6-012-fall-2005/static_resources/39bc0031c17ab2e600c3d4f2fe0291d8_final_soln.pdf` | parcial: P1(c)-(h), P2(c)-(g), P3(c)-(f), P4 (enunciado del zip no coincide en P2; gm8 impreso mal) | `9736d273b86bcc4e2f35d0f57bc1f8bc5fa0a1fcd1e65b0690e62659d03f5140` |
| `6-012-fall-2005/static_resources/7fea3ea85172cb3b011a7e6266b42648_q2_spr01_soln.pdf` | parcial: P1, P4, P5 (P2 y P3 son graficas/dibujos) | `cf16cde89c440432fcadfe3d5ea16852a11564b4f07fab9619faf71c03256ed3` |
| `6-012-fall-2005/static_resources/8c8aff477926dc39ca1d9f3f58465fb0_final_spr01_soln.pdf` | parcial: P1(b), P2, P3, P5 (P4 cualitativo) | `7b161a53c9efde7db4d04543a51e4eb0c38d4539bdd9be0049d078f7c8c876aa` |
| `6-012-fall-2005/static_resources/9f444b243ff839b716cd93bdc228dec7_q1_spr01_soln.pdf` | parcial: P1-P6 (discrepancia kT/q 0,025 vs 0,026) | `35d19bde2026359b6ba7c3e1344599971107d7a2a932d2e8ab464a8193c3cef0` |
| `6-012-fall-2005/static_resources/aeb55de8e341858c94bf4c1250c5c26a_q2_soln.pdf` | parcial: P1, P3, P4 (P2 son graficas; VT de la figura vs calculo) | `5b460f9c3e0386f48cc52cd1bfb83e5374b9ab15b67ddb80c861815237bbe55f` |
| `6-012-fall-2005/static_resources/d103021e7630d3ec1402b78a6d55f072_q1_soln.pdf` | parcial: P1(a)-(h), P2(b), P3, P4 (cifra VFB impresa -0,15 vs -0,173) | `2a9f669df766aaa65ea4d944ee9b9cd4fdbad169f61a808bd6cdedb3081c2229` |
| `6-012-fall-2009/static_resources/0eb078baa49e2ae523de83a4329cecd4_MIT6_012F09_exam1_s06_sol.pdf` | usado: P1(a)(b) | `fed7f48827064439420c1166cb1b81388040f721267d3d6abeb6c1cf53349b12` |
| `6-012-fall-2009/static_resources/12df3e5dc374f56d353f8d4f1f121b8d_MIT6_012F09_exam1_sol.pdf` | parcial: P1, P2(a)-(d) | `79a95bafafecf34a9514dc7c8342dfd9317cecc6cfda6ee08c5b096e135d0cf7` |
| `6-012-fall-2009/static_resources/16d3e1b848dec36cfdede18c9257289f_MIT6_012F09_exam2_s06_sol.pdf` | parcial: P3(a) | `05ce14258ee4259414316687f495ea123f36a045cc645ec082ed8cdfd2b7b8ce` |
| `6-012-fall-2009/static_resources/3ddd26017ee70a492eb3a46f6fad856f_MIT6_012F09_exam1_s08_sol.pdf` | usado: P1,P2,P3(a) | `2e1b0d4a2dcc1b1b018ac86948ad26c860a5efcb7ede53d88698cdbfd813b0f4` |
| `6-012-fall-2009/static_resources/6b0e910b2b0625b7fc457baf435c9bf7_MIT6_012F09_exam2_sol.pdf` | parcial: P1(a),(c) | `af0f0bd2c64861620c4085bb9085745489417a81add94dce8fb59f6eed6dc945` |
| `6-012-fall-2009/static_resources/76d81e87e446421226c49abfe3c693b4_MIT6_012F09_diagnostic_soln.pdf` | usado: P1-P3 | `d0fce4b97ca1aed6480ae2fb6712a6bb05694a311287d0b9fe9768db04673e58` |
| `6-012-fall-2009/static_resources/aaf1a3d0c8170abca86a7dbcc723b90a_MIT6_012F09_exam2_s08_sol.pdf` | parcial: P2(a)-(e) | `913eed0facf518dff0296fddf997754c529964cd8a9392062c97cf30a8976681` |
| `6-013-spring-2009/static_resources/MIT6_013S09_sol_exam.pdf` | parcial: P4 | `020ae24b122ef85cff800103155735de31b1170696a07a2cd34591e5996d92f0` |
| `6-013-spring-2009/static_resources/MIT6_013S09_sol_pset02.pdf` | revisado, no sirve (fasores y ondas planas, sin circuitos) | `d427629adac5ed16cb1dbb48192d54a5107bd9f4463dea5c3e6a660abded606e` |
| `6-013-spring-2009/static_resources/MIT6_013S09_sol_pset03.pdf` | parcial: P3.1, P3.2, P3.3 (incoherencia con el enunciado), P3.4 | `8fb9c68d726bff97b5666b2e5f483c3fc16887bd1550bc41f21c9e3b1516fade` |
| `6-013-spring-2009/static_resources/MIT6_013S09_sol_pset04.pdf` | parcial: P3 (RC en serie, motor MNA); resto no probado | `18a204bdfd0e094218702868902f88253b8a43927d9b2b44010dbf34da5f5858` |
| `6-013-spring-2009/static_resources/MIT6_013S09_sol_pset05.pdf` | revisado, no sirve (polarizacion y optica) | `7f96033e9055223629ed577703c60946c4dda45d53f71c6000ba66cb8651de48` |
| `6-013-spring-2009/static_resources/MIT6_013S09_sol_pset06.pdf` | parcial: P6 | `20b4a3a482bad09e3fc82c8e8aa5796dce3df905df1462e398bbf8f7f1657a66` |
| `6-013-spring-2009/static_resources/MIT6_013S09_sol_pset07.pdf` | usado: P1(b)(c), P2(a) | `1a5a95d82aaab970e73b07ce0b5a6bf212d5b133875de67bcca1ec6103fae01f` |
| `6-013-spring-2009/static_resources/MIT6_013S09_sol_pset09.pdf` | revisado, no sirve (reflexion y refraccion de ondas) | `2c665dd231f373270f9df0eb778d9ab3310493cc792a309adf64566851c8b5dc` |
| `6-013-spring-2009/static_resources/MIT6_013S09_sol_pset11.pdf` | revisado, no sirve (antenas) | `6b96f2f4080371c09f5889a8d1af2bbb3fa548b12bb30169adbcc0b9cc67ed6a` |
| `6-013-spring-2009/static_resources/MIT6_013S09_sol_pset12.pdf` | revisado, no sirve (laser y acustica) | `9d14edf4a4efa2488fca121f352ff60c35971048100cab8a73af972035c39ccb` |
| `6-013-spring-2009/static_resources/MIT6_013S09_sol_quiz01.pdf` | parcial: P4; P1-P3 no probados | `2b8a30eb6daf9a77d9663a5a3f18d40715d7f2bf0b659ebfbf624a6e3a600954` |
| `6-013-spring-2009/static_resources/MIT6_013S09_sol_quiz02.pdf` | parcial: P2, P3, P4; P1 no probado (figura) | `35573f0ea488dea5e94ec71a92c1602c44b9bf5bb66458e7f950f559aaff452c` |
| `6-101-spring-2007/static_resources/64f6dc3e1fa161b791a5a83bff1f2940_st07_ps1solution.pdf` | usado | `d8877096f2b1349df7627e642f0495530c5dd8fd58fa710a21aa1e1885c5090e` |
| `6-101-spring-2007/static_resources/b242fdcefe3789f2445c34ab16c1626f_st07_ps5solution.pdf` | parcial: P1 (motor), P2-P4 solo aritmetica/algebra impresa (sin figura) | `19ec5671c7b7e7d02a8c3892fee331f381ae9f7b84fc4a4fddb219be1938f3a8` |
| `6-101-spring-2007/static_resources/bbdfeb20f17dbf102e7112e8d4cd9c73_st07_ps2solution.pdf` | parcial: P1, P4 | `e3bdf12de5a7ad427b6f6089aa103196f1e832e795ce6446d71052d1c8582ec6` |
| `6-101-spring-2007/static_resources/c25bbbb68dec2ef8d981d4644e3d261a_st07_ps2solutio1.pdf` | parcial (copia de ps2) | `cd969c271e39a43d6fe9ee5e0ca2f47f4270df5e8289cb7ee0b55f68bd04f159` |
| `6-101-spring-2007/static_resources/ed14486ba436e94fc67f7885b36dcd52_st07_ps3solution.pdf` | parcial: P1, P4 | `791d426b06f2562688409408f42e97d72ee7e9e8222073df444cd6e2704f8f79` |
| `6-101-spring-2007/static_resources/fcbf53caf88f379809d99a3795d65b41_st07_ps4solution.pdf` | parcial: P1, P4 | `223051399db79ef6ebf075c4b38a9c0a163e5f5bbae722f9b93c64789517d456` |
| `6-622-spring-2023/static_resources/mit6_622_s23_assess01_sol.pdf` | usado: P1 (unico, 3 apartados) | `fe7851de97d72ca6b58e27f64708d5f64a45d48f2cd5e54601755769bbfff953` |
| `6-622-spring-2023/static_resources/mit6_622_s23_assess02_sol.pdf` | leido completo: P1 a-c (unico); (a)(b) motor `estacionario` (zeta) coincide; (c) sin confirmar, el motor falla cerrado | `ac34b5da4396f111658f012b97af2ba2fbafdf9c2ad74a6a15ff85c6586444f5` |
| `6-622-spring-2023/static_resources/mit6_622_s23_assess03_sol.pdf` | usado: P1 (unico) | `d64ad14e98eb10895ce24cca259034a6b671aa10d71391baefc97a93f429b455` |
| `6-622-spring-2023/static_resources/mit6_622_s23_assess04_sol.pdf` | leido completo: P1 a-d (unico); (b), (c) V1>0/V2<0 y (d) D=0.3-0.4 coinciden con el motor `estacionario` + `T`; exclusividad de (c) y D>0.5 sin confirmar (falla cerrado); (a) dibujo | `c25d4a12522eb81a6c7dce55d368c75ab91f81cf5f79792be9c7c99d0087a0bd` |
| `6-622-spring-2023/static_resources/mit6_622_s23_assess05_sol.pdf` | parcial: P1 (Rth,jc de grafica del fabricante: no verificado) | `e4670a2f0136a19252e9118a36949c6be5dba8670e04aa0fd78649008c111af2` |
| `6-622-spring-2023/static_resources/mit6_622_s23_assess06_sol.pdf` | parcial: P1(a); (b) cualitativo | `249c9ff5680f803ab44ea1dd5db5c505b8f77e2d29af09a01bce1cf80f37d047` |
| `6-622-spring-2023/static_resources/mit6_622_s23_assess07_sol.pdf` | usado: P1 (unico) | `f091fb800b62d127dfcf1cf6b33ce738c81834655cb9839301fde7c7e55bcc8e` |
| `6-622-spring-2023/static_resources/mit6_622_s23_assess08_sol.pdf` | usado: P1 (unico) | `5859e38021d4a55ec181898ef04d98533f0331a6cedab85a159d2432ee513bfc` |
| `6-622-spring-2023/static_resources/mit6_622_s23_assess10_sol.pdf` | usado: P1(a)(b) | `b459ed5959dbc43c76d6c5e0ac11f0fb5caade774ad025abed7623c10cce878a` |
| `6-622-spring-2023/static_resources/mit6_622_s23_ps00_sol.pdf` | parcial: ver tests | `7b39264e954dd7049bd65d369cbf8f43540d9782317c174b1a0715b5e0bbc8ba` |
| `6-622-spring-2023/static_resources/mit6_622_s23_ps01_sol.pdf` | parcial: ver tests | `e1954ac12774d8739b168a8dd55dbaffa009c94361af953b22430bc9476ab503` |
| `6-622-spring-2023/static_resources/mit6_622_s23_ps02_sol.pdf` | parcial: ver tests | `cc5db30c99656a1ec9efb67c4c4d7538ff6761ee0a8e2231fbf5745fd1f32d33` |
| `6-622-spring-2023/static_resources/mit6_622_s23_ps03_sol.pdf` | parcial: ver tests | `5044433fd4b26502c1f1e12d746948f7dc60d5e0509e744bc104474e879be2fb` |
| `6-622-spring-2023/static_resources/mit6_622_s23_ps04_sol.pdf` | parcial: ver tests | `a3295ee1f0ec31d3523f246b0240c4ad375952a657a10246e53db8c30a319cf7` |
| `6-622-spring-2023/static_resources/mit6_622_s23_ps05_sol.pdf` | parcial: ver tests | `c2f74a4c659adc1c463c5b8dbc80ee4175718d6b67fbf63f196da935a3ce275b` |
| `6-622-spring-2023/static_resources/mit6_622_s23_ps06_sol.pdf` | parcial: ver tests | `39fcd325520f55d7578fcc665af6ca03f89b2e2d866e8ff9fe528e315a78bc12` |
| `6-622-spring-2023/static_resources/mit6_622_s23_ps07_sol.pdf` | parcial: ver tests | `2cf28a01aee25be56f61effd67dd4099370207dfc25d28a2a4f27ff2ef366673` |
| `6-622-spring-2023/static_resources/mit6_622_s23_ps08_sol.pdf` | parcial: ver tests | `0057f6bc5a7cf9c1d5dbefbb2ba37323599ea69fc00594521f5f54b6554e7b14` |
| `6-622-spring-2023/static_resources/mit6_622_s23_ps09_sol.pdf` | parcial: ver tests | `585b7ebd3a94719e700a4870582f83e24b81fd462157d517c4ff78c6962138c5` |
| `6-622-spring-2023/static_resources/mit6_622_s23_ps10_sol.pdf` | parcial: ver tests | `eb55827a5fbe16899166a607eec26552e212faf37741337f9ad25038a341f811` |
| `tudelft/1._Single_phase_rectifier__with_solutions_.pdf` | parcial: solo aritmetica (THD) | `38c06aef824217a888ce1b57a532b0b20abae1074d0179b3b86daffa16c4d054` |
| `tudelft/2._DC-DC_converters__with_solutions_.pdf` | usado: HW2 P1 | `5295640a27e803efd9d20521f69e830407c70c41728f57c6839f1a83364b9b73` |
| `tudelft/Answers_Exam_ET4252_20070830.pdf` | parcial: Q1 VCO, Q2(a)(b), Q3(a) | `465c89e1f0715a1709217fea7aef212d692e3048d84fbc8c0db0355aac80725a` |
| `tudelft/Answers_Exam_ET4252_20080123.pdf` | parcial: Q1 VCO, Q2, Q3(a)(d) | `2de131454ab1639c84ced2b2bcaaaf5d98894e4f07689a305d24ac7c8d4bef30` |
| `tudelft/Answers_Exam_ET4252_20080828.pdf` | parcial: Q1 VCO, Q2 (Q3 MOS no probado) | `002bdbfa0280eb7f41af4d68d5d1e41c8cfb8e85e4e271c292db9d40c6e816f9` |
| `tudelft/Answers_Exam_ET4252_20090121.pdf` | parcial: Q1 VCO, Q2, Q3(a) | `1aef920a0b187bc2df9d7181143ea2f8d88355ebf1ccff308301ee2b548410cb` |

Resumen por estado (cuenta de PDF, no de problemas): {'leido completo': 2, 'parcial': 52, 'parcial (copia de ps2)': 1, 'revisado': 13, 'usado': 14}.

## Lo que no está en esta lista

- Enunciados (`*pset*.pdf`, `*exam*.pdf` sin «sol»), notas de clase y transparencias: descargados pero no usados como fuente de cifras.
- Ejercicios con figura que no se pudo extraer del texto (6.101 PS2-P3, PS3-P2, PS4-P2/P3, PS5; 6.012 exam2 S06 P2): hay que leer la figura en el PDF original.
- 6.013 (revisión 2026-11-15, PDF a PDF): `sol_pset02`, `05`, `09`, `11`, `12` no sirven (ondas, óptica, antenas, láser; sin circuitos). Los tests nuevos están en `tests/test_circuits_mit_ocw_6013_ampliacion.py` (21) y `tests/test_circuits_mit_ocw_6101_ps5.py` (7). Hallazgo: en `sol_pset03` P3.3 la solución impresa usa B = μ0·10⁻⁵ T en vez de los 10⁻⁵ T del enunciado (alcance 5,38·10⁸ m impreso frente a 674 m literal); el test fija ambas lecturas.
- 6.101 PS5: el zip solo trae la solución, sin enunciado ni figuras; solo P1 está probada con el motor, P2-P4 son aritmética o álgebra impresa.
- 6.003 (revisión PDF a PDF, 2026-11-15): son señales y sistemas, no circuitos; solo se probaron los apartados autónomos y legibles en el texto (`tests/test_circuits_mit_ocw_6003_ampliacion.py`, 50 pruebas; `tests/test_circuits_mit_ocw_6003_examenes.py`, 13). «revisado, no probado» = leído pero con las respuestas en figuras, gráficos o ecuaciones ilegibles al extraer el texto (`sol02`, `sol10`, `sol13`, `sol14`, `S10q2`, `F09q1`, `F09q2` y `final`, este último solo ojeado). Un `parcial` no dice cuántos problemas quedan.
- TU Delft ET4252: solo las partes autónomas (VCO, lazos translineales, integrador dinámico) en `tests/test_circuits_tudelft_formulas_motor.py` (PARCIAL) y `tests/test_circuits_tudelft_et4252_motor.py` (Q2(a) por el motor; el antiguo `..._et4252.py` se retiró el 2026-11-29); las preguntas cualitativas y los esquemas no se probaron; el Q3 de 2008-08-28 es PMOS y tampoco.
- 6.622 evaluaciones 1-8 y 10: soluciones manuscritas leídas como imagen (60-70 dpi) y contrastadas con el enunciado, en `tests/test_circuits_mit_ocw_6622_evaluaciones.py` (18). La evaluación 9 no tiene solución en el curso. Rth,jc = 0,27 °C/W (evaluación 5) sale de una gráfica del fabricante y no se verificó.
- 6.012 (2005), 6 escaneados leídos como imagen (62-72 dpi) y contrastados con el enunciado. Los ficheros heredados con oráculos propios (`..._q1_spr01.py`, `_q2_spr01.py`, `_q1_fall05.py`, `_q2_fall05.py`, `_final_spr01.py`, `_final_fall05.py`) se retiraron el 2026-11-16: sus apartados pasan por el motor en `..._q1_spr01_motor.py`, `_q1_fall05_motor.py`, `_q2_finales_motor.py`, `_final_spr01_motor.py`, `_final_fall05_motor2.py`, `_q2_fall05_motor2.py` y `_6012_formulas_motor.py`. Hallazgos (los PDF no se corrigen): kT/q del enunciado 0,025 V frente a ≈0,026 V de la solución (VT 0,55 V impreso vs 0,51 V); ganancia del inversor CMOS impresa 11,7 sin el factor (1 + λVds) (modelo completo: 14,6); VFB impreso −0,15 V frente a −0,173 V; VT = 0,11 V leído de una figura frente a ≈0,07 V calculado; Ai impreso 100 frente a 93,3 exacto; en el final de otoño 2005 la solución imprime gm8 = 40 µS cuando √(2·8·100·100) = 400 µS; y el `final.pdf` del zip no coincide con su solución en P2. Las gráficas, los croquis y las respuestas de texto no se probaron.
- Límite de este manifiesto: no cuenta problemas pendientes (no hay inventario por problema), solo ficheros.

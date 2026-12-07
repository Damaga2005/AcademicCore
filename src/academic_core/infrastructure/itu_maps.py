"""Mapas digitales oficiales de la UIT: descarga bajo demanda, verificación y caché.

Los mapas no van en el repositorio. Se descargan de itu.int la primera vez que se piden, se
comprueba la huella SHA-256 del ZIP y la de cada fichero extraído, y se guardan en
``<user_data_dir>/itu_maps/<conjunto>/`` (o en el directorio de ``ACADEMIC_CORE_ITU_MAPS``).
Si una huella no coincide, falla cerrado (``ItuMapsError``) y no usa el fichero.

Sin red, o con ``download=False``, solo se usa lo que ya esté en la caché; si falta algo se
lanza ``ItuMapsUnavailable`` (los tests que lo necesitan lo informan como no verificado).

La interpolación y los cálculos están en el dominio (``satcom.itu_grid`` y los motores que lo
usan); este módulo solo entrega texto verificado.
"""

from __future__ import annotations

import hashlib
import io
import os
import shutil
import tempfile
import urllib.request
import zipfile
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from academic_core.runtime import user_data_dir


class ItuMapsError(RuntimeError):
    """Huella que no coincide, ZIP corrupto o fichero inesperado: no se usa."""


class ItuMapsUnavailable(ItuMapsError):
    """El mapa no está en la caché y no se ha permitido (o no se ha podido) descargarlo."""


@dataclass(frozen=True)
class Dataset:
    name: str
    url: str
    zip_sha256: str
    members: dict              # ruta dentro del ZIP (``interior.zip/fichero`` si va anidado) → SHA-256


DATASETS = {
    "p1510-1": Dataset(
        name="p1510-1",
        url="https://www.itu.int/dms_pubrec/itu-r/rec/p/R-REC-P.1510-1-201706-I!!ZIP-E.zip",
        zip_sha256="3363eafc8e15969136c1e491e26819b5c2c027a64df7cdcdd3ff97fee481c4a5",
        members={
            "T_Annual.TXT": "f6bffe4b18a2627078ebcfda5a73201a50086b418ee34a708f092827d64ed6c4",
            "T_Month01.TXT": "6fea86f65ff479f269f918d131ea7e396795595cf4556bb9e0cf557aac7887b2",
            "T_Month02.TXT": "a41caf454ba58cb4a5c533302b58a55e51e229464884adcb2806582b290ea27c",
            "T_Month03.TXT": "c2fe59b4e9b7ca6f224d5ed485dff3b22de25e41c784249aa1875b961b648e93",
            "T_Month04.TXT": "fce0452a4dd06a797e7e2c8399118e2cb189a8f297a8a0c6d46073d795ce288e",
            "T_Month05.TXT": "1578f17e95fd9503bebd1fdbc442bbd3a959c607dc0c5db9156956c726c5b3b2",
            "T_Month06.TXT": "62bcfe7bf3c395535dcab8f5f3dbd34d0fa6be255b4f8e9c4a1ed2f913394f88",
            "T_Month07.TXT": "d8fa4b0546efffe8fa732854e9421c37b9313b471e636562c943ccc2b7a71550",
            "T_Month08.TXT": "0db18e32d0503bf2138547911731c98cc2d2a236abb21f0b225abfb15009af61",
            "T_Month09.TXT": "ae52c0152c0665a805871bfac8c9694a794a7beb6fe57e36d24f2c4cc9113265",
            "T_Month10.TXT": "58a7d65d4f449d9cd790e538e894fe7504e5d08b56f2cc64d1147343e6d5fee6",
            "T_Month11.TXT": "5f1fc213ef893f31120621025d05af707f7c415c9dbd6d428b080a5a749aa191",
            "T_Month12.TXT": "5198ac84b278383df585b40c30c68e3edf56d214f8c95d5f5a0c152c88f42103",
        },
    ),
    "p837-7": Dataset(
        name="p837-7",
        # suplemento de 361 MB (incluye los datos del Anexo 2); solo se extraen los mapas del Anexo 1
        url="https://www.itu.int/dms_pubrec/itu-r/rec/p/R-REC-P.837-7-201706-S!!ZIP-E.zip",
        zip_sha256="e1d9f09f69432550ac3f7b71632753cd3ec338825c0de0e34ca7076a00791321",
        members={
            "R-REC-P.837-7-Maps.zip/P.837_MT_Maps.zip/MT_Month01.TXT": "934a8d000375ee7b8ec546642f79e855a584246eaa32aa0166d4e8aef28fe4d7",
            "R-REC-P.837-7-Maps.zip/P.837_MT_Maps.zip/MT_Month02.TXT": "4fcd6be6c0456d4b12af0e6b82f202e4f5259586ac1ab7e317210ecb310cfc6f",
            "R-REC-P.837-7-Maps.zip/P.837_MT_Maps.zip/MT_Month03.TXT": "cd5de1da77833f7ce1e6ad152b7f20dafc78d9779b21f691b43c5c9a80f2973c",
            "R-REC-P.837-7-Maps.zip/P.837_MT_Maps.zip/MT_Month04.TXT": "0e904a7ac0a7ebc2a87ab730d97f44c5711b200c92f169f1708c7be180dd0ccb",
            "R-REC-P.837-7-Maps.zip/P.837_MT_Maps.zip/MT_Month05.TXT": "1b8e4dc67734ef9fbb41ceb0eb7df6038c58ce73fc24d35b92cb0577d8e8a46e",
            "R-REC-P.837-7-Maps.zip/P.837_MT_Maps.zip/MT_Month06.TXT": "3c8018d3b8b57d89e55ab7106c6a84e7282ad913e06d0647716c4f4b2669071c",
            "R-REC-P.837-7-Maps.zip/P.837_MT_Maps.zip/MT_Month07.TXT": "57c437c2b2a5047336dd7fbbb23c456996b5a6003437caca28abc2adc06c8c39",
            "R-REC-P.837-7-Maps.zip/P.837_MT_Maps.zip/MT_Month08.TXT": "c6a48413e78cda87e296bce0ccbf58c7981a5f772075c0ebfd84e55e7a999192",
            "R-REC-P.837-7-Maps.zip/P.837_MT_Maps.zip/MT_Month09.TXT": "8866ecafe1b68a9cd8c5019b63b64f260d411f63eaf958d09c80f391a46bf075",
            "R-REC-P.837-7-Maps.zip/P.837_MT_Maps.zip/MT_Month10.TXT": "cef10e2f4d89ea38206876ab00e0999c4ff58f9bf4d2294a4c669a196e59cd57",
            "R-REC-P.837-7-Maps.zip/P.837_MT_Maps.zip/MT_Month11.TXT": "707318043f4cd8f288e0ba938244892da1177db8b15ff7201f309925c8598f46",
            "R-REC-P.837-7-Maps.zip/P.837_MT_Maps.zip/MT_Month12.TXT": "0afc8613177c669a7c1b79850f84bb01af0920fcf67d44aedf8ae91d00bd9f61",
            "R-REC-P.837-7-Maps.zip/P.837_R001_Maps.zip/R001.TXT": "360cc6fa81df0403ba00a881cc2e0d58cd67123187dd3244f79273bdb330e553",
        },
    ),
    "p1511-3": Dataset(
        name="p1511-3",
        url="https://www.itu.int/dms_pubrec/itu-r/rec/p/R-REC-P.1511-3-202408-I!!ZIP-E.zip",
        zip_sha256="ba4eb8e06ae2c5056661a1aeae0eab059d2891c4a8eec21f8241a4760c9d6679",
        members={
            "R-REC-P1511-3-1.zip/TOPO.dat": "cbdb8a98405da39f81e3265b218d4816d1215a2fcdba23d623259c39c43397d9",
            "R-REC-P1511-3-2.zip/EGM2008.txt": "47c4d7a45e171a50bb49cdc85f0444bbfbcfbda39d17951e86e9272f645b1baf",
        },
    ),
    "p453-14": Dataset(
        name="p453-14",
        # suplemento de 249 MB (anual, mensual y otros datos); solo se extraen los N_wet anuales
        url="https://www.itu.int/dms_pubrec/itu-r/rec/p/R-REC-P.453-14-201908-I!!ZIP-E.zip",
        zip_sha256="b9eaf20c7f6a5ac657130d6ed74730fa42e182192e1c340e939f593282980ed6",
        members={
            "P.453_NWET_Maps.zip/P.453_NWET_Maps_Annual.zip/NWET_Annual_01.TXT": "15cb3c6a39bb3e183cb8d4b2a38dd9fe8842d9c4f22d079c5af72cfcbb473c75",
            "P.453_NWET_Maps.zip/P.453_NWET_Maps_Annual.zip/NWET_Annual_02.TXT": "e9286418fcb66fd73b2700bd5164e929b53093c1898b4ff5d9f529f831184613",
            "P.453_NWET_Maps.zip/P.453_NWET_Maps_Annual.zip/NWET_Annual_03.TXT": "5956a07cc2ad5b688789bcc63fa2034e4aae0e5c64a7fb1d61ae7ebe4fc66536",
            "P.453_NWET_Maps.zip/P.453_NWET_Maps_Annual.zip/NWET_Annual_05.TXT": "15cdc316cc5e5bc58583e63bb8f993ff6ffd1f11e7b1113f71299c9dd7031e33",
            "P.453_NWET_Maps.zip/P.453_NWET_Maps_Annual.zip/NWET_Annual_1.TXT": "5e73b3de77802dad5aedde30fa1d05ce325190645b1afbd6265d9da5d13673ef",
            "P.453_NWET_Maps.zip/P.453_NWET_Maps_Annual.zip/NWET_Annual_10.TXT": "9d839ec2019cffe655e94a31f48ef412006cc613ee989b039d99f4dabbe19987",
            "P.453_NWET_Maps.zip/P.453_NWET_Maps_Annual.zip/NWET_Annual_2.TXT": "c4156229dcb1529252eaf7fa1a34cb2f2dfdf8842b72873d7df490d818f55c92",
            "P.453_NWET_Maps.zip/P.453_NWET_Maps_Annual.zip/NWET_Annual_20.TXT": "a82d609966727da11ba643af88311ac812c308bd3df484ba8c871d74d1f73bcd",
            "P.453_NWET_Maps.zip/P.453_NWET_Maps_Annual.zip/NWET_Annual_3.TXT": "88da02ed6b0accf06e93be5af878372b6a050db741174ab5882f5e4676cdadca",
            "P.453_NWET_Maps.zip/P.453_NWET_Maps_Annual.zip/NWET_Annual_30.TXT": "2875a4f3f48e26b1a604db5c97e7ac18b552b5bb4851e089d03ade94e8947a45",
            "P.453_NWET_Maps.zip/P.453_NWET_Maps_Annual.zip/NWET_Annual_5.TXT": "eba587be951a1392a3e2c016d54cc2e33fdd10fa5fde4aa31755bad2508d3e69",
            "P.453_NWET_Maps.zip/P.453_NWET_Maps_Annual.zip/NWET_Annual_50.TXT": "37c4d0630a6f66d9d3e0de709ea80f0b7e71bcc091e8671988c93a04e7b36b85",
            "P.453_NWET_Maps.zip/P.453_NWET_Maps_Annual.zip/NWET_Annual_60.TXT": "59eca31b4f33fad19179f68df319b7ab9509129a255862e2ae6ff71b4c187e19",
            "P.453_NWET_Maps.zip/P.453_NWET_Maps_Annual.zip/NWET_Annual_70.TXT": "3885cf51f7f7bc9c9f4a65278bc9afb1500b42014bf59d9d45159518fd34f0bd",
            "P.453_NWET_Maps.zip/P.453_NWET_Maps_Annual.zip/NWET_Annual_80.TXT": "1988cdd1f54b888a25982426c8390e25d7ae7fad6fb5be9dad88cdcb21ef14ea",
            "P.453_NWET_Maps.zip/P.453_NWET_Maps_Annual.zip/NWET_Annual_90.TXT": "a6b892583b2bdd5cdee26dd8119d4944dd02a3ad0ff5b703a3d5c29e06de933e",
            "P.453_NWET_Maps.zip/P.453_NWET_Maps_Annual.zip/NWET_Annual_95.TXT": "2042e138308294cde6ed7044d7670a3bc8888332dd697e119303637c35b64c4a",
            "P.453_NWET_Maps.zip/P.453_NWET_Maps_Annual.zip/NWET_Annual_99.TXT": "451b5d261e0e785813e14a6ba60c5d39705b838c1ddb2448a099875bf12d2e9a",
        },
    ),
    "p836-6": Dataset(
        name="p836-6",
        # suplemento de 218 MB; se extraen TOPO_0DOT5 y los mapas anuales y mensuales de ρ, V y vsch
        url="https://www.itu.int/dms_pubrec/itu-r/rec/p/R-REC-P.836-6-201712-I!!ZIP-E.zip",
        zip_sha256="beb4631ee2832db19803d319c0a9d76384f4f4695dd1d04105e469d385a6fc4e",
        members={
            "TOPO_0DOT5.txt": "cee8e103b2cbd1b16cda269ceddf61291ac86144b77404fe76ba54bccf3c6ece",
            "P_836_Maps_annual.zip/Surface Water Vapor Density/RHO Annual Maps.zip/RHO_01_v4.txt": "c61422c25966148cce241199e3c054c79cf525243888855c452bb5e3c9688e05",
            "P_836_Maps_annual.zip/Surface Water Vapor Density/RHO Annual Maps.zip/RHO_02_v4.txt": "0a9790c13da2fe1cb70121776008c26cb2a12a3d75595d6b922901fd6ab4eb9b",
            "P_836_Maps_annual.zip/Surface Water Vapor Density/RHO Annual Maps.zip/RHO_03_v4.txt": "4c35de6457b833245f9fb596f506b5250ce2fffca3ed9076669d3be87206ac83",
            "P_836_Maps_annual.zip/Surface Water Vapor Density/RHO Annual Maps.zip/RHO_05_v4.txt": "44ff2a6359826e7672246928126f38aa895d0bc3458a4154ead1467d808caf0e",
            "P_836_Maps_annual.zip/Surface Water Vapor Density/RHO Annual Maps.zip/RHO_10_v4.txt": "c563ac3e4c41a299c08f4ece313293b424642bafce48bc863769840ff06455b2",
            "P_836_Maps_annual.zip/Surface Water Vapor Density/RHO Annual Maps.zip/RHO_1_v4.txt": "d0924ca5fe2c617f7c52cd19bc146b0e3cb897556f6100a00b19ec70ae6c9af2",
            "P_836_Maps_annual.zip/Surface Water Vapor Density/RHO Annual Maps.zip/RHO_20_v4.txt": "bba42ef0639f46d153129c9d494a6c9565ae509d61a1bb828fa3eada792d7a09",
            "P_836_Maps_annual.zip/Surface Water Vapor Density/RHO Annual Maps.zip/RHO_2_v4.txt": "7010793a1d1147d344b96c8e5550d39fdbd9129dadd725addf0f9fa45bad277a",
            "P_836_Maps_annual.zip/Surface Water Vapor Density/RHO Annual Maps.zip/RHO_30_v4.txt": "eb2ef57be8226733b7bb592f02fa07b18fbacda55d65d0ccee16c0c628f38b58",
            "P_836_Maps_annual.zip/Surface Water Vapor Density/RHO Annual Maps.zip/RHO_3_v4.txt": "5915b5bd056b39b7b3073f41d67acdda013e985259533519c0df16958d604032",
            "P_836_Maps_annual.zip/Surface Water Vapor Density/RHO Annual Maps.zip/RHO_50_v4.txt": "4d8b1e5017a4a9ce17526382d18472f05979c40231106b16d80e620d70767204",
            "P_836_Maps_annual.zip/Surface Water Vapor Density/RHO Annual Maps.zip/RHO_5_v4.txt": "618c0607045b505500a77f723bb7f487768905f237635a54f0a120fe3fe6cb43",
            "P_836_Maps_annual.zip/Surface Water Vapor Density/RHO Annual Maps.zip/RHO_60_v4.txt": "0b7e6187aea209e960db62b7f527a14b603119ed2b0c78364a4351b922d26355",
            "P_836_Maps_annual.zip/Surface Water Vapor Density/RHO Annual Maps.zip/RHO_70_v4.txt": "6914f93795c3f036c99ab89f7ada73125bdb25484e78221995a9401cbe242631",
            "P_836_Maps_annual.zip/Surface Water Vapor Density/RHO Annual Maps.zip/RHO_80_v4.txt": "7efcc01b8c6b86e6ce267575e4848c4eafd5edf9b3b4d8e28d1ba4e16959b02c",
            "P_836_Maps_annual.zip/Surface Water Vapor Density/RHO Annual Maps.zip/RHO_90_v4.txt": "e7c485c96d134a1eaa9b468657e9fef8e8832c0474aa930ef218a51f505b27af",
            "P_836_Maps_annual.zip/Surface Water Vapor Density/RHO Annual Maps.zip/RHO_95_v4.txt": "237afb37c2d32647efe9f8d1f749dc34af8f7a8f3db70e707f97c9789a9dae6c",
            "P_836_Maps_annual.zip/Surface Water Vapor Density/RHO Annual Maps.zip/RHO_99_v4.txt": "1e4f2ea6510dea108615670a74f704536c0d13e3164d5d9a2d58e1c83165e5c2",
            "P_836_Maps_annual.zip/Total Columnar Water Content/V Annual Maps.zip/V_01_v4.txt": "9aefbe016a85a65cba88e702dc3e8242cae776b308657bb88944716752eac960",
            "P_836_Maps_annual.zip/Total Columnar Water Content/V Annual Maps.zip/V_02_v4.txt": "d13ac53cf1fd7cad115e40556614040d1639769ef498c542c8cb1f190393ea6d",
            "P_836_Maps_annual.zip/Total Columnar Water Content/V Annual Maps.zip/V_03_v4.txt": "56ddaf674e8f8acde93192672e2e72cf78b117a6a5ec9410b98f99b82efe1da7",
            "P_836_Maps_annual.zip/Total Columnar Water Content/V Annual Maps.zip/V_05_v4.txt": "e259e33aa50760f10af5f5d36808f10b26d753cc0c992b07eedead0ee77ff51d",
            "P_836_Maps_annual.zip/Total Columnar Water Content/V Annual Maps.zip/V_10_v4.txt": "721374477b5b1fac7e87970716afe0346c87ffadce458ab5c1a7fc0fc3b66fd2",
            "P_836_Maps_annual.zip/Total Columnar Water Content/V Annual Maps.zip/V_1_v4.txt": "b7e6db0eab741abd93f43c160b45f28df33c45075e74a7d7837c04d96e29e419",
            "P_836_Maps_annual.zip/Total Columnar Water Content/V Annual Maps.zip/V_20_v4.txt": "b6ed90b7ea4f61d38b03f20e81d699a1fd30a6133ce193f759f8c7d621c4336e",
            "P_836_Maps_annual.zip/Total Columnar Water Content/V Annual Maps.zip/V_2_v4.txt": "f47b6b2e7bbb97d10f6588a32417ba74b6c6934b17d135eecee209091fe6edee",
            "P_836_Maps_annual.zip/Total Columnar Water Content/V Annual Maps.zip/V_30_v4.txt": "4f5b25fac0983c378a90e6ee04b03c16cec69fce9bcf63fa3f254a627526eba2",
            "P_836_Maps_annual.zip/Total Columnar Water Content/V Annual Maps.zip/V_3_v4.txt": "d9eacc0a0dbceb8e1f6f1af4be4e0a7316d541d6519b222a297769fcdccf673d",
            "P_836_Maps_annual.zip/Total Columnar Water Content/V Annual Maps.zip/V_50_v4.txt": "8b7837f9aaca65e032b595f23cd55b75bd76f544545a85affb6bef83f7d50bad",
            "P_836_Maps_annual.zip/Total Columnar Water Content/V Annual Maps.zip/V_5_v4.txt": "96dc350f0df6f3a29fff369419765d4e4da91937d940833593c5b691d4345075",
            "P_836_Maps_annual.zip/Total Columnar Water Content/V Annual Maps.zip/V_60_v4.txt": "a069083302bd0b7076240b106db5eda986a54e28b6c38bb2c3cb35f587356d6a",
            "P_836_Maps_annual.zip/Total Columnar Water Content/V Annual Maps.zip/V_70_v4.txt": "1214097440aa8b6d0f72f25e05a92ea678e489dd171e7fa1e41a8abae270d538",
            "P_836_Maps_annual.zip/Total Columnar Water Content/V Annual Maps.zip/V_80_v4.txt": "1d12dd2654edef5efbd6c807bb6c8ddc22aed66a998b641ab89acdc858226e36",
            "P_836_Maps_annual.zip/Total Columnar Water Content/V Annual Maps.zip/V_90_v4.txt": "29f17748d25677c79cc42753b9fbc4b67f4402da4128ea83f337c5a4890d5708",
            "P_836_Maps_annual.zip/Total Columnar Water Content/V Annual Maps.zip/V_95_v4.txt": "efdd5925e193e0ee82448743c154de2ea2fc921ddaccfacc015fc5d0aa513f16",
            "P_836_Maps_annual.zip/Total Columnar Water Content/V Annual Maps.zip/V_99_v4.txt": "eeef78479752753ff959aedc5e6dd7e9744c0f3d5dba7f05a5e3b73fbe128c9f",
            "P_836_Maps_annual.zip/Total Columnar Water Content/VSCH Annual Maps.zip/VSCH_01_v4.txt": "624f227b909468c8cf0be162d586ae86c924d0b7bfa0b49dab9570b5b4dfd79d",
            "P_836_Maps_annual.zip/Total Columnar Water Content/VSCH Annual Maps.zip/VSCH_02_v4.txt": "43775777e8e003a2a57be601f0511e3c88a5a9ce2bebfab71cea8dd6bbf3347d",
            "P_836_Maps_annual.zip/Total Columnar Water Content/VSCH Annual Maps.zip/VSCH_03_v4.txt": "9f503b43d05ee8022c3355e8172835b0f5efa4e039932ad348b8d9932a138252",
            "P_836_Maps_annual.zip/Total Columnar Water Content/VSCH Annual Maps.zip/VSCH_05_v4.txt": "4217d4cd396318cef2112ad7d04d26f31168845b8c7a4ed4c0ff57818dd18840",
            "P_836_Maps_annual.zip/Total Columnar Water Content/VSCH Annual Maps.zip/VSCH_10_v4.txt": "be7c4590ffa50c533232c0267e5d8fb09c3a7461b75bb6824ca968aaadb1fe86",
            "P_836_Maps_annual.zip/Total Columnar Water Content/VSCH Annual Maps.zip/VSCH_1_v4.txt": "d5f46436919d3192dcda924510f254c1f080b4a24ee294eebe62c65c28c6918e",
            "P_836_Maps_annual.zip/Total Columnar Water Content/VSCH Annual Maps.zip/VSCH_20_v4.txt": "60f917d17cbc7412a709e09c9cb8ea36fef6a9f8d824ce3d1672c524c12295ba",
            "P_836_Maps_annual.zip/Total Columnar Water Content/VSCH Annual Maps.zip/VSCH_2_v4.txt": "4eaf446ea125376a4cff2753037cb431babdd817421a2839be7b5483932b3cec",
            "P_836_Maps_annual.zip/Total Columnar Water Content/VSCH Annual Maps.zip/VSCH_30_v4.txt": "956c435105a3a62393788522aa9d853771f0926f1d039fd879e8cb2aa50f7f8b",
            "P_836_Maps_annual.zip/Total Columnar Water Content/VSCH Annual Maps.zip/VSCH_3_v4.txt": "1a557d4438eaaea7eff2289333e8994ca8b4ec0a10c97c2e1ea49fffd025e84f",
            "P_836_Maps_annual.zip/Total Columnar Water Content/VSCH Annual Maps.zip/VSCH_50_v4.txt": "8337b98b3caee721e8de985cbedbe234f63bc58ad8af70dde5da62d04e30041c",
            "P_836_Maps_annual.zip/Total Columnar Water Content/VSCH Annual Maps.zip/VSCH_5_v4.txt": "323a02aab1eabe98097e10d833edc1d7f56e088f3037342959c097a16fc3d81f",
            "P_836_Maps_annual.zip/Total Columnar Water Content/VSCH Annual Maps.zip/VSCH_60_v4.txt": "9429259e3ea39d7839ebe43eceb66f4db0aa2f37f8230e1f0210eea85a044ffc",
            "P_836_Maps_annual.zip/Total Columnar Water Content/VSCH Annual Maps.zip/VSCH_70_v4.txt": "b580553900235fd0c09c86c6ddbbb96d294080d4b09ac4c8329aaa5da9e26dd5",
            "P_836_Maps_annual.zip/Total Columnar Water Content/VSCH Annual Maps.zip/VSCH_80_v4.txt": "49ab397f51a7e63b160c91014a8c04425e84d2c9ff560ac4283f5e7a177672e8",
            "P_836_Maps_annual.zip/Total Columnar Water Content/VSCH Annual Maps.zip/VSCH_90_v4.txt": "eea25f96976bad65acd676a4fe33687a4d390fd16aedce119d1c92c5f6c02a7a",
            "P_836_Maps_annual.zip/Total Columnar Water Content/VSCH Annual Maps.zip/VSCH_95_v4.txt": "92aab8da2bd1afb51f9684c2c36fe44ddb76b067f44a0c39aed53c1abe74b385",
            "P_836_Maps_annual.zip/Total Columnar Water Content/VSCH Annual Maps.zip/VSCH_99_v4.txt": "2e4f781f142ce2bc4e203f85452f44c5dccfb53ccaa0377dea1ada6e5983f8bb",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_01_10_v5.txt": "2cb0ca9bdb0b6f2e5dffdce688d52fb6a6251526a51b1c748d758d919c3c6fb4",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_01_1_v5.txt": "7d0a7804c0dad6b051b18479636964ad6166d9e1c81aa171c924952f3b281c57",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_01_20_v5.txt": "dfab5db016423cb7b549d4c1814a0cc5c8cc1c14f8073b6516ba4ff01e09ce5e",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_01_2_v5.txt": "17b0848e575e261abd6a50115aa51fd18afaa3f263f78bf502592f875530edef",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_01_30_v5.txt": "38bb30b1f9a23051eb38eacfe44133dfe3a25b185f237d2c654394b988be0f6f",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_01_3_v5.txt": "a47e4a09d79d2c1239818a6f16de74187bf74f2dcf29a7bcc17051a3d0bb40fe",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_01_50_v5.txt": "86db974a3c4bbc91e23d1591f2831de64e3feb38a1a576b3ce7dfffab0a2f66c",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_01_5_v5.txt": "1ab700d5291e9ae54ea8dfaad237ea1e86953f89bab294656410cc0d7fea5672",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_01_60_v5.txt": "c71b21c55014072f50d0f4566d541b2088be67b520bc5f43b418513ad9817540",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_01_70_v5.txt": "0506d2bbf02445e0ea0d948db1ab1412820fb025e78b5bed380bc026b6d7cca2",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_01_80_v5.txt": "f67bf25659a2c8931dba0d08e8d685c4089a87ed3f6f44e3a0dfa274e1e5b461",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_01_90_v5.txt": "8e4989c473f3bd8cf32bcfba3e7e7d86cf3f91b7ea4bcb286346c55ea2276838",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_01_95_v5.txt": "b25c3132ffed26718c5fbe3fea0a923496855b12297df23fcf2abbc686448778",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_01_99_v5.txt": "1729d57472f54df6a07ff113bb6c9a536949c921296b2b40ad56c55961f8e70c",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_02_10_v5.txt": "d51399f26362100cc87246b7b1f61f914e3cd6e4378a27692a80c266672fb436",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_02_1_v5.txt": "8197c1c959db3cedbcae58aa485fbadc85126e98d88dbd5116beb48e2d7461f3",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_02_20_v5.txt": "1ce9be0bf9a76ed17df61e310d70e7e8b09319c8ff55573271411827f6778194",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_02_2_v5.txt": "238da9fd509092a57dda8a00966bd8c78b104c27c2261e45e6018325b4f44c74",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_02_30_v5.txt": "b8fe8061c078f23e75f882b3c99ab2e8184a82757f22e76f36e95fd84fc49ad5",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_02_3_v5.txt": "629feeaf0394856e0b5d892bab600203571023865870a237cef9d55d0fb14e6a",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_02_50_v5.txt": "10c5666868f72e02aa76f587496a5336e23250eca6270a7aee736c8d9266616e",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_02_5_v5.txt": "6658d5b0a7bfef5f4e6d08e7978619feffd88903d8d36e9de31842eed71bbafd",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_02_60_v5.txt": "35e1cd08b8e2b5c42c10d55c7cd2684ac812a5fa78f29672bad58b058d3b0395",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_02_70_v5.txt": "1af859afd48f7984383394fc1efc9c698beadc3e4bf10d3618bbf2d85d601e8a",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_02_80_v5.txt": "96aeadc1a97e7409a67d50a3f72eb095dca0d1a83278532e1e69356d62da124a",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_02_90_v5.txt": "0697e55a729c8b6f8ba90fdc7aa605e00aa3bfa75f35866e61d75767d8038448",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_02_95_v5.txt": "78647d4990f0efa9574a22c47156987f2a4518072baac9e4cbc7c148856086a6",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_02_99_v5.txt": "f98383b0ffd9888cbceec7b44eee32a1ab2ec4502c5cef398519834731b3e8c1",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_03_10_v5.txt": "3b731abd715f2a6f3a3b88c0a500a8db42ea7ebaf33b5d3846b0ade4d7312b76",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_03_1_v5.txt": "9940bf964f196c3a6e31325fbda8495a3a4c12694bde22c3572ebc8dd265a0a1",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_03_20_v5.txt": "13582588a9675b1c246f4985ec4bd5059aa3b6a8a15e2b8f892ee8eacce9483d",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_03_2_v5.txt": "445a3b157da52bdde96b04c6ade4dff9fe12b5eedd5473a2651950fb26d9a726",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_03_30_v5.txt": "94126e285499e5a2cfa80f443fa46eceddf3a4a98a4f2b037679ee4da4d4c382",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_03_3_v5.txt": "1c2b24e64c32a373886538cb991ce53e0aeed8a4fe7d08ec572ed568e8732367",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_03_50_v5.txt": "131175b737d9f8b81b7d1b2858ad96d69c37433a7fafe478f19efcba241a6d04",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_03_5_v5.txt": "ad7144ff04552df171c375edb9f1ac0a17cad8b89bfe6ed3fda5f64c501be6b3",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_03_60_v5.txt": "870cd8a89813036a75678c13526efcfa056e55c533990b5bc8c6b6df1be538a4",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_03_70_v5.txt": "d2b75183bf27fa4fd2cce196458e2954cf583ca408f6a6fae1c19f6ac19ad74b",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_03_80_v5.txt": "48191b0d51cacd1d0c511d3ad5344372591a4ad38484fe4fb07d11fcd7169a75",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_03_90_v5.txt": "79b3cf12f893fea95b5f024c24cd8646d572ad7c08e25aeb2e8c9fdfe479548d",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_03_95_v5.txt": "9e7e5d33d4172e8ce306ef524117d7f48ea1a76f53e8692050fd884e80255e64",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_03_99_v5.txt": "6d38b33a1b874144b7cfe4c211a80abf4cb45f5eabed5be79a883df00d5af5e9",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_04_10_v5.txt": "ff573082df181a5bb6ed363be0bbb657e42f08dcc1b3303fc4a22cb19fe99248",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_04_1_v5.txt": "104e3560300d4a988178eb86553c71b7b3601213fa8c23d278a25daa028c6ae2",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_04_20_v5.txt": "0a0f087ab0474d0e9d65f06245d5f6919375b7b047fa662125f08e42f0bffb5e",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_04_2_v5.txt": "9b4276d80a3986278749118c412e949401169e04346cef46d8586e195cfe0a11",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_04_30_v5.txt": "931b470b0d31c6e6bc55e8f5f54ca2f14f89f046a947863c5fabb567db16eb42",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_04_3_v5.txt": "fa59037ef14e95eaa45aa041452af5f6343fe48037cc92c125e8111e67f65e76",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_04_50_v5.txt": "60b1ffc6a6005f2b7dd22494320634ba1ea8810b238297a66153a96d3feec41e",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_04_5_v5.txt": "6e6f49c947029a33067a50f672b3de0025f2c51c803866af90444d3a146792ed",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_04_60_v5.txt": "9e7755b1738cdcc013432820fc5b9f8163b58d27f571cea07739260fe1c1b146",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_04_70_v5.txt": "4cce0582995e0645dcaf4ccef28bc84ca1d781772f27e6d3e62f8974a0ee8d3c",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_04_80_v5.txt": "a16fc9f29b00c2f2e22e7daea99a851fc10701623d60cb175b83087b7823c5b4",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_04_90_v5.txt": "c60e6d37eb175a0dad701bdca5a343ecfbd35121a3aea001fd424f506d05e6e1",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_04_95_v5.txt": "aae649e832ee5fd6f5fd06e532b70de3a40eb2c18bfd744e2a8ed5be46bf10b9",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_04_99_v5.txt": "69ca1260b9e14db6f8a1ef1c6728200780c2c58ba3dd45d762495bfb0ab56ceb",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_05_10_v5.txt": "aa24b9e32d7b95c053d92cbcdd74d0207746757fffe42600325985a7d334d052",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_05_1_v5.txt": "48ee016ecd70de926411a04a89335b6c1697f920a68f74949b31c973944b5412",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_05_20_v5.txt": "f4ce2e80e9fe88a58f9c4f1b8c0929aaf783fe6a4cd9be702b7d101fe757d061",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_05_2_v5.txt": "8cd4f33504460f89a0ccc47be3c5c372a2ea05d267d4062cec4f2097e1615b47",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_05_30_v5.txt": "cc3fed0f26dd975c9bbef38dd71fc37c50fcd238e7c5c2617471c9c155d68fcc",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_05_3_v5.txt": "9c2235abf32e80d5e7a9939a773721161c18be2768be9c49a63fe27ecb5124c4",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_05_50_v5.txt": "99d81e1b8200bf1cef5c0f97db9d3b003b70035bfc04fd6bb99bc8506ff7bf1f",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_05_5_v5.txt": "657b16f7ae57b5d5c5f3854fdda11acaee4d3697219484eef1c47d544e347e0c",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_05_60_v5.txt": "1c3e027854e750ea6d3f96b33b7c21a9f56444dc599379652a7b14e4ed0c667e",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_05_70_v5.txt": "d4debd2ec926f431c1296050461986a72eb8b5ff751270b32b8d33c18f701ef2",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_05_80_v5.txt": "fffedd0def1ec2a722e8ef2c1d8a5349c8a1ca6f7129af18f9f1f0d2c0ee3646",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_05_90_v5.txt": "6eddd81af3a5ac31bd850ade405082ebc1a3ca0a0a95f58828211f0d49b4faa7",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_05_95_v5.txt": "a0748614e15ea82f31d5cba39f72d2621b138fddedba07c1e43d856a3ea7f18e",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_05_99_v5.txt": "26c1f94ba0f2187d067ef92be2d91cce57a8b741f77116498905153f721d97f1",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_06_10_v5.txt": "6bfeb5723b99e7665555009ed558d82cdc3d623230ae9cca7b29029c07d2f0b1",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_06_1_v5.txt": "7b9476b3c69f7199967454988d6a020ab63e89286e2033f4133fc8d228ba328c",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_06_20_v5.txt": "db2f4966f4e49817cd3d74b10c9f971b504daca7e51f24fe98befe66ad92a1a5",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_06_2_v5.txt": "3382996637f8c208b2ddcc91f215f3e776d3e8587c34ebd4ad3735c0902b1c6b",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_06_30_v5.txt": "8fd240c88f58972a22c0c5e2740b7e546c7660e42fff6c62c9897044f1d82457",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_06_3_v5.txt": "61fc6e03398c0ee8cc28eadd39fa442532af034ffc7c57cf81082f898c8fc153",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_06_50_v5.txt": "e074cf160d0a8de858997b57a0a49d790be2692f48023cf6fc50b1352778cb4c",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_06_5_v5.txt": "e88bc92d9f7c4f453f99994cb1fa3072e757eaac9e0a49655c8b4b30c26a21e6",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_06_60_v5.txt": "f733a497a3133b4e239985d7be8dc1fbb50b7cf4bb3f3e6859b5ffb387a40c8f",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_06_70_v5.txt": "7ab36204e7d663774108b56f4cef4919f666910039420eb29ebc631778d85db5",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_06_80_v5.txt": "dc3819e871d33aa0bedc52315a05e5d49ffae5064079d9a08b3a628697329e96",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_06_90_v5.txt": "75cba544848601de6909ae9c5219bf02f865dc007c387aa4bc94651df421d496",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_06_95_v5.txt": "a2c12e42be3664728dde621a22b87f7f626cb2e12fb7e856d7ec2aa1b9266d54",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_06_99_v5.txt": "d2ce87db180a13f3c7ec8eca2699ef956956aff75fbf81261b3b74433fedbeff",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_07_10_v5.txt": "ed813541f335ad9f584dff1297af14fb4757d9d8078a4c0743dfb675cf1de8ba",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_07_1_v5.txt": "d923919710d1b5766f91ba0482995f0e36b5da6caefc13294a4dd571729beb25",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_07_20_v5.txt": "02f7ed12bd650e8f28c695349aeb49893d8728a088422078558a71b9d1c6c627",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_07_2_v5.txt": "1f7ce709c44c7a0622c58edcfe4d9188fd3c83df43894c3eeb03fb11917f0c61",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_07_30_v5.txt": "f6ca8aed0e8e06ef61cec43c375c37e8dbfabcca6684c00dd9ca36d583c2ba64",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_07_3_v5.txt": "033f855bc5c9685dc471562c3f75964ff67f305aee70cca5138803871b322fa1",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_07_50_v5.txt": "344343af98cbff45376f482d6a5d9b06769e93f35bb27d828b73156d99f49d55",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_07_5_v5.txt": "8e1ad96b3f344f4ec64dc0c1cdb2941c50f0dfb93ac3a4c387d7c21771391c3e",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_07_60_v5.txt": "8dafbe1e7f7b0787d4ba09302fe701b01fc66680ec7cde42f0105265dca27afd",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_07_70_v5.txt": "fe55e3cf9f8b25853f99aa8cabd62394cc02a737711e53046c58701a5d64d197",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_07_80_v5.txt": "8d7c3d2f6c049d9b46a022f30f8f461b761155f1f383ce82008ead3db7050c0d",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_07_90_v5.txt": "7b5834a6d9406172de2ad369cdbf74a711d35c96351073fd39cd1bb81cd45f57",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_07_95_v5.txt": "cbd35c411326e57da6c4098fdc6e920da969a95f0a7c9afad769b86c7015d077",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_07_99_v5.txt": "e2d417c7acc5b58ca0f60979ee437df269a9fb05e8b9833d793aaf5429ca8f53",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_08_10_v5.txt": "d63aec69d7b07c907df744d7c5be7b87271406ba6ec4219de1b6e793ba0dcdec",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_08_1_v5.txt": "2b29fd15af508c844bdbb1bef58e96f86e8faf7ca71cb3f458e7b8df4f3f0d94",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_08_20_v5.txt": "906d6e36e953d1391680f9a1ea1752483eb990ce5b7c4948434fc1210010f3fd",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_08_2_v5.txt": "d147885c5fcf0ca7ce36fa2f713bffecc2b5621629d00664b55380c09628684e",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_08_30_v5.txt": "a3ce1f1b25f026075a8a52abcf2162436c29b12950b048d060902b2a4c74c576",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_08_3_v5.txt": "39ba5c01ff31044e3b813e62d52729c358f3edd7c3c7b05c88c871e443b91973",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_08_50_v5.txt": "0c39c50d145043ded59277d3aea5e436b9c5d4dceb400fc91481dd8595a80d5c",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_08_5_v5.txt": "6c2dd95b4bc4a12dbe1fa269725763f8dd3afdfce81503b8cbce70fb09eae2fc",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_08_60_v5.txt": "46d73fec1d5691d4b56d7856b351ad9aa175c3e1e84c9edea5c0366729cdb0bd",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_08_70_v5.txt": "8acf03191ac38e152e33512e14effa56715b934c702d8776600ab40e9fc1f5cf",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_08_80_v5.txt": "201b311eaeba5da417b947ea9fda6cac0cdad9c6300defc0563ad4859214c029",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_08_90_v5.txt": "d4e55b4c1fb84d08057c05eb2759a76b96009512d9ba66f5586398e998508dd7",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_08_95_v5.txt": "f3abbc0701d885a18b9cf868fd0c4ae652a34bc9a7c074ffe52b8df711d0672a",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_08_99_v5.txt": "b5ee0705722602dd92c0d040d099c82a8b50369092d29b455a24137c9011e6ff",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_09_10_v5.txt": "bea3f1ead7b6e03bb4d3a0b51f3b3c6acc07faf2cf0f3e3f88c720a43fc2d91b",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_09_1_v5.txt": "213edb8fc6497aaa4b5a9f337c074b71c2de0de6a817b331d5808db4cf36bf4b",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_09_20_v5.txt": "82cfeaaab0d27d0347cebdb38d5a569828deddd3957f4d25aa5a6caa0430571a",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_09_2_v5.txt": "142a1b49a326849688808a0185287796de17041bfb3d136516c073bd7d6f0d12",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_09_30_v5.txt": "895f94f69777de42f4cdebd8f65b429fe033647c5bfd25a9785f2bb204b696be",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_09_3_v5.txt": "20a2cfa473add6adc79f12be5de55601884264ea730cc4e2ffee2705026353ec",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_09_50_v5.txt": "06e426f36b6c024dd07e6263167818aaa84ff0ced0839025c9481ac1d14a2728",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_09_5_v5.txt": "05c246a16917b5d56c8bc92447018957f9b3e829e490673cbb17f6fd23e26447",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_09_60_v5.txt": "8f3272c206602451b78a76445dde868b8fb49dce3f2392b88479573e8108b591",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_09_70_v5.txt": "caf166488babd10f89fce1432071312520eead4e203759db9c747c763f0663b5",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_09_80_v5.txt": "7c5c9f55a52c6b5bb28afaafb70c3cf8a9c68f70e5b33b93fa7d69c181aba5a1",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_09_90_v5.txt": "e28d8d3d36b22e59ffc189afbe51920b22a7d676ce1335b7e444130746916ffd",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_09_95_v5.txt": "5fcf7f87e2772f14cf4a31233885fb31a25ce71b5885467e4877dd957977e41b",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_09_99_v5.txt": "14265eb595b362ecafb7091a56914abbb391fc8a86eb9c683ab6e8e50ee8b350",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_10_10_v5.txt": "bf029f4e7075d7676e5330e19670c38e6f40e89cadae9300884741fd4a356479",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_10_1_v5.txt": "01ddab2e56fda90ad4a605d1f653b3bfb8e940299016b9f6355494ed52d6780b",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_10_20_v5.txt": "f40a104573441ef109fabaf5a3570f23131db7a1be62b223616396349419387e",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_10_2_v5.txt": "5504707c2664126c494016cfe2d2e6b53bc7dbe1082a13d4cbd2601e4b84d382",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_10_30_v5.txt": "3443997d751121b9f9a909fff18c4694f055c7e9ccc905976e88e26fe83016bb",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_10_3_v5.txt": "e61ac44fd7b26a915c69e9d8eeae75ab1e005632d35842c33b629a2f8c0d7a92",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_10_50_v5.txt": "58be375589350a9fe0233d8613bcf4d9bc315819381d82cb7f8c16c03f5aaf97",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_10_5_v5.txt": "835c6d505ac1fa1ba9c823cde588ea873ddae23f66c7fe9a1b2e59daf336954b",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_10_60_v5.txt": "3a7384b348da9410938c8e797fa4d5c0f5f240ff78890a7bcc4a87b3778678a2",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_10_70_v5.txt": "8ddd479da04636446a9728d6cadddb33337db5494816d31dcf8e00fadf5bf476",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_10_80_v5.txt": "d5a40bb6bdfca8a48929820f1f269d44cc5ab950568bb2f9b8f569cabfed7558",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_10_90_v5.txt": "05032746fdbe6d007f56ad0132b3fbc7b00c8290d84b92c6f1ab3d6c504f98e2",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_10_95_v5.txt": "2a739477f4fe877b8200eec7490b9c3349633b84683c4ff22c5b9f9827af8169",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_10_99_v5.txt": "fee0417e7c5eb3dbba01e00f4e0b5f550d21ae30511eedf4e683b145266404a9",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_11_10_v5.txt": "6bcd48f1d23eaf0f80742538db1968de42b67be603477b86386ba9ebd0e097ca",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_11_1_v5.txt": "1535bf68d0b90aac3f72bbe154f66accc3f92fef0ebefdb05de9cec0cf9c79c6",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_11_20_v5.txt": "18434d27a8f84985f741816eef0057fba7446b5b42985b5c01062e20824b8580",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_11_2_v5.txt": "2e376030cd1b0e970c86312d01afcfae6c8868cdb75f07dc9c81104a22682ef6",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_11_30_v5.txt": "5bc8d02ecce22e0884fd2377ee213a228b4a413a8e3bba4bec7bd05573bf43ce",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_11_3_v5.txt": "4983d660b3fa16c592a2cbb27e7c609e211544fe601a5ddbc36cefca643c0499",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_11_50_v5.txt": "264531121d48760da88e495f314a3b9b6604c502687416f42ae12e48110eae03",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_11_5_v5.txt": "e38dd2e95296923c6de33e3c5b9822043c38f5ff2c24511696792cfb35c553b3",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_11_60_v5.txt": "c8fb93a950639e2dd3312490e3871fc92629696051938ecd2b2fa878ba14260a",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_11_70_v5.txt": "6b856b986ab08243af8609c4424d3e3f8e8c25cb301091f57e6f57d6c3304470",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_11_80_v5.txt": "0d6cdc2b671c1f81876f202851e58f4cdef9f381cde28ea509098e1846630ee1",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_11_90_v5.txt": "4b5f01892d0dc89df4c0f388931102f907d18d7ec4e1d09b42efbb48ffdb2f04",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_11_95_v5.txt": "fd75bde1225a0d1633f6b8f7a385105fda3b50a192e1b29d279f7bc6487d5acf",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_11_99_v5.txt": "725a1107d87943b53e99bd4b1b0e9cfad701dd9ea742a8fbef4c65b033895c5e",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_12_10_v5.txt": "1c056fc7bddc320d48feb64386c0ef465e180a10826a7f5939ab34bfe4bd153b",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_12_1_v5.txt": "5d24d6898c3a6937a386dbd7cd3e14d2bfdb0d42adf556502b1a2dc98e334f31",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_12_20_v5.txt": "074477aa0e3f07fa04d8ad6ecbe28def45669b95e3fc23df4e7583bed4d3c9eb",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_12_2_v5.txt": "d20a1f935cec8ae5e4522edcc9565b57e82820b14749bb547666e762ada698b3",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_12_30_v5.txt": "e7ba1f9898996e05ce3fe9718bfd2b36f4dfd3b0d52d8eed15fb083055624832",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_12_3_v5.txt": "6a64abc1a1d7f90e121920f0824361fb562984c69da40b6d810e9b321c6bac31",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_12_50_v5.txt": "6e0ccd8fe009efaa9f2b0c36df5bcc4404c86c1ae1bcaca4f25119a7e4f4963a",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_12_5_v5.txt": "b7a6f6f49d4970cfbc2a729811feff86d13e17fae2d9c624a38862edd3f0ce64",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_12_60_v5.txt": "65a88cbe346165e28e3bf371f692ba1b87e05e471ef8ca17acb97e33e295341f",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_12_70_v5.txt": "2897c38aa729e84012113cb78b56116a3cf445678ebaef3306715005d25842bd",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_12_80_v5.txt": "caf9e2651f606b5dfae7ccdf626722df3ae68d30de47f17976a8b5ac73e80f72",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_12_90_v5.txt": "149e447a78df40c238963323394dfcb5bf5c5601558224e5c3c0caf37148e09b",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_12_95_v5.txt": "1c8b6b64be00ba86667c5f4981bf53186d2199c182923f14a48168d7cdecd470",
            "P_836_Maps_monthly.zip/Surface Water Vapor Density/RHO Monthly Maps.zip/RHO_12_99_v5.txt": "521b1a96be91fb49172946ac4b1bef5e3542f3bb3674a24c2f7af27be43d46d6",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_01_10_v5.txt": "d6201620076bfe73b3bdc97421f509fc3e5b84847aca791497c96c2f5239ac61",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_01_1_v5.txt": "885490adf03307ebdd38d621e04799b7860ff499aa28182751d1e747f475afaa",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_01_20_v5.txt": "f7af2b2e445886e7e34b5724f0e1e8c94732fb0d95222ed45199b92b69739234",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_01_2_v5.txt": "68e5d03b51b6c8aa004de7639d7d72a29b5dfa60185f5e9d9c74de9ac33122f6",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_01_30_v5.txt": "104d555ad66e4c56eb8a7d046bfc176085f20bcd7c44e0afe98307c007b88eb0",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_01_3_v5.txt": "a106545290d690254a87199aed5a8b5991b5329eda932b90e5a83b141da16e36",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_01_50_v5.txt": "7022e76f84bf5ee558d345294b3a293388818db5dde980c51abef02c40551d8c",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_01_5_v5.txt": "92a3b9b3abde24850faeab2d454aeaeeaa6cbf3efbb6cf3250ed1232b868f486",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_01_60_v5.txt": "b85df8f56d07926910991b26d867c247a901848a5257c4adc7a4b0df85435958",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_01_70_v5.txt": "f7bfb2c1f7f226c9cc36fac9402005828dccb8f4ac8ce5b4d813c763e75185b0",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_01_80_v5.txt": "be76c5426fcbd889d46176344a98247daec416e37c7c160d7da79006f4379d45",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_01_90_v5.txt": "8cb2365d7de3f3d473cb6ce4cbd61c71344eefa1a56312cfc6767d6e810489b5",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_01_95_v5.txt": "17876b8182a3a81d796e47662ef552dd9e0f51b05e4ab0926e36052acad91016",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_01_99_v5.txt": "b9cf9b0f794fbef35b4ecbf6c34d1101e8126b378c8224ee39498ee6c8e9618e",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_02_10_v5.txt": "20eafbbf0f0a5a500434cbe6ce5efb0e736c32849c9ee79101160da0afec0a60",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_02_1_v5.txt": "b93f383fee559a2c0fa96bde28dae9464afa1ef6c19bf44128db3b1da64a0a0f",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_02_20_v5.txt": "6cc31a23d71e9044a563f995136fbdd67c3e83726339e655d7fc34c711d40e60",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_02_2_v5.txt": "76c159762be83e78445961d3efd42cb38727adbe00764307deb7f704c7ceb1e6",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_02_30_v5.txt": "8039e66b706f694426b4361c3d6d7659d3fd08f433b2bbbe76531204b521d663",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_02_3_v5.txt": "b6beadcecf3accc00c87e5046d48fadfb4dfce6e232982af4149e33e19acd454",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_02_50_v5.txt": "21d0a8bdfaa1b5aba93fcc56da39e22ce64adbeb017d65f020dc9ab4a3b0e79b",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_02_5_v5.txt": "569c2a4cea7304503393ff572d35262444226eb0288a28e7ce08fdc838c69bfc",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_02_60_v5.txt": "b9381b8d183bae6278b7113dac1cfa7a7d1a42ad89e77072de044e7fb1256be1",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_02_70_v5.txt": "87c43f7fbc3c5d3f66991eadb5af99e2c2dd686e43432c33210ea4ef3bb2963a",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_02_80_v5.txt": "532447747f7a03469ae39866d6675baf4e501953b4be50990b0f062b696f5d0d",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_02_90_v5.txt": "bf198dd7b0fe131dc532a21a3530eca7d9c65572d585d30656b07eba89411c72",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_02_95_v5.txt": "c8b3317ae8b07fcf951e6fd8e1760bd04c023a11d24feaded45e2f796058e654",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_02_99_v5.txt": "ed51562fe2acdc610d8ce3f494a4fd9ce931f9e65c2f29705f2109ade8925a78",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_03_10_v5.txt": "0a820c8c3cf513218406855867fcdc70d236e992cfe9312c3b6b83fbe2cf3da3",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_03_1_v5.txt": "be83eb6285df5399a5ea114f793a9135f5da79f01f24ccc36c99d6358f27d9bc",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_03_20_v5.txt": "7d1be82208fe57342bd8340f6c88f1091e6656ee05633c6980e1d68489b63072",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_03_2_v5.txt": "923107fd43e47f856df398f99a6e56d130dcd337e8c90ce413384fb49c6cfd5c",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_03_30_v5.txt": "8f55cf013a0bc7d7e5bd47a71fc5e70893e4719ae1750e0888e5fb17d656f61e",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_03_3_v5.txt": "83d98c38dcde0b4fb812cf7df486f94190ad3453b7dbc68d8a2fd7530def6564",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_03_50_v5.txt": "58af4b0f7cfb7814567beb037cccf9d364b1d210dc50f56b520649e93b7d990c",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_03_5_v5.txt": "f6aab1d39d07f183955c22629ff9ef34d1a5c918b8467a52fdba5cd0ea5e1998",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_03_60_v5.txt": "1465cfe1de6f747665ef0eebc24b67391423ecb86fee94396a790db8be62b6a3",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_03_70_v5.txt": "881652f0af1341cd4dc079b8772a848aba14387eaea276cc0604c439c03ea381",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_03_80_v5.txt": "8d52aa354108f3280225eb375fbbda37b68c1c27e778e811c69802db7be0666b",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_03_90_v5.txt": "307ebc74936d4d7749226e60e0884da7b0feed08e67a117598a475aa693a145b",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_03_95_v5.txt": "89299ce15fda71d84970f4e1457ab99a114c706ae5bcd15004d0b1343dc89c2f",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_03_99_v5.txt": "2a34292a4ad3ea3cee6a05a6d4cd534a21750f613dc7d6ff8cf5f359d70405c0",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_04_10_v5.txt": "77387edf419666f7a2b784cad9369a1a2d255ee5f48b976b68f95c755881a3c9",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_04_1_v5.txt": "a9e0a87bea4992715141999454230d4f581a4df05e7b662729be8d3b448b8df3",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_04_20_v5.txt": "49dc51fb92b48b4d93ea60c12f55e9d60d6f09316e8b5a60d307e6d07021327b",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_04_2_v5.txt": "34b4761721893b2ba3a5e4a9fa8f6bee60400e1b2a035425355417cd26d21569",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_04_30_v5.txt": "0174314049b179b89d79b735433cf97cf45b72c8af77f7b2943dc5b1c5309f12",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_04_3_v5.txt": "bcb7da6cf6b2490b2234de996821478168b487badfd8ba5e6a5a75a4e69d334e",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_04_50_v5.txt": "8c13830309d8cfd29f74d0e68bc7856dac9df51853367388a6f2c304bf3b9305",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_04_5_v5.txt": "bc5509a2ebbbe87fefa00d241eb0615c57ddd4853240801faffce6d45751f003",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_04_60_v5.txt": "40a7d8f6ef6774a541be9e9ba28fb2307d33403c9e3a6a1f56df6f96ad1e8855",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_04_70_v5.txt": "298368d4c5d2a8ab6d32bdfb3712ae91c8c73c1c12649599f3d6448f79f9ff6f",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_04_80_v5.txt": "22084baf4da810353c2552ad7e479e49b36e1cf2573965dc9dd8a9b677378a14",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_04_90_v5.txt": "cd3835a2bce8728346c816009957f88c8dcbf63069cd8f74267890d6dcc7d2a5",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_04_95_v5.txt": "dbbffff520ba9f1482f04356780f87dfbcf02b27941784e17597480c52b80809",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_04_99_v5.txt": "ddf615be8c40bfcb23e7813b7a2b9237020dceaf8ff02ae57af64f70c5c60cb3",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_05_10_v5.txt": "1779444bd42287d1d931014d759c53702e562c3c55f088b8a3070367317830db",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_05_1_v5.txt": "5da0765167d18f8ce82d63d0cbc7d898794a40e25f4d53d70de5080e4abd2e9e",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_05_20_v5.txt": "b62f43e58561bff732f4d119f99715c274ad7afc6736b716cd71935f12fdec8d",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_05_2_v5.txt": "db6c6cc30d2bc6762765f1054f0de4454bc4ba58697911afc0243512594673f9",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_05_30_v5.txt": "8e4a91785a20d268fd42b3ba3c61b25063d515aeb9dae0a25d2346ba30d3b04a",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_05_3_v5.txt": "ecadd41f684e1968bacba52d8b500a1550be31ea3790a26c87d591ed7448e874",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_05_50_v5.txt": "2a812169d0035841ffeaee2315fb2f36aeadd69d1a4e620ed301fdae27f36261",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_05_5_v5.txt": "69dc33440df6a702ba59a3f479018d661f03d419000fc0d91f1c0518b4a9b7d1",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_05_60_v5.txt": "c9c6459e17d84ec30302a9c04d239bd07a1a8c61ad0eb69f4c2d5abf7dde711b",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_05_70_v5.txt": "5f0a3795cafe821ef037bd3e85e38593e99972da35a365c0a2b2aa63885f8b7a",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_05_80_v5.txt": "a0d97287f375a342db9986b607fe8f58755be4ac71da51dc717e764872f8226d",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_05_90_v5.txt": "6b6b6fe6a2db2cc275aa8f33d40526a9f8e18e270fc8bfd5879c5b1fa139b2aa",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_05_95_v5.txt": "5d932ca6c14c4556b93065e3a3c0e18414e2218a2fe32e8e1f99110e048e3bac",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_05_99_v5.txt": "5deb3f3c7ff8f06eb2940559daf7affdae35ce8fb18069414c9e2710d0ace7c1",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_06_10_v5.txt": "24d06001b149a4411253adef155af31bfaebba153e2b3c9925a1b6492af88149",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_06_1_v5.txt": "6da3da4a9920394448928e952898b4be08c8018ab1ff024f859ee0e51980cde5",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_06_20_v5.txt": "3eba4dbb4813db5c73ae3c3b1e2715049f8eaf65a2f2ec83c4420ed08807b845",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_06_2_v5.txt": "c03097ffee59467b50b55c119b9aef48f92a969f6e86a58662917f04392b3da6",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_06_30_v5.txt": "b73b162b5ee783e5285457ce828c09a9519477ab078436b3abe58bc30cefd3ce",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_06_3_v5.txt": "15f672cf2668402cf561312f8f318700ee0e4d07b3a5e5a9452dcf9a101457d2",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_06_50_v5.txt": "c5ec2611852aa8377184d15d5c90be56baaeaae571ab9ee3f3911d203ce02209",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_06_5_v5.txt": "aafe2f32098c407e7cb26020ad7b25dde3f64e752ee565ca53c73c1a70062c21",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_06_60_v5.txt": "195ab7a268be715ed0612b2bb6b42ef991fe0bd14ba869b6247df6800ac83949",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_06_70_v5.txt": "0990b605d561759df89084fc97d2a5fadf2052ac3ca40faa6f617733e65dcaf7",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_06_80_v5.txt": "63c965885519a706e4af74ad097facdc520c5e35477c46551c5bc890642dc582",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_06_90_v5.txt": "6cf840309563bdc362896ba933a9784db8923a62eae8e50b767f96fb91054d53",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_06_95_v5.txt": "9c08e29405428e6338c14d7ef890078522ed8ef05ac62a3edeb09135be705b29",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_06_99_v5.txt": "af61078600720ecbcc895e74435d95611d305fe9b5fd94124c216e7ba12e07c8",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_07_10_v5.txt": "70f482640e5221491fd018c3e047bc456b30b0dc9c1a344a591a8729695cb6ca",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_07_1_v5.txt": "e742ca31dacc66c444ea1689708f12ff1007c93aaa616a7494f019b227799eaf",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_07_20_v5.txt": "4e34359c8f57739c6d5f552de852b23a44a6cb53d59d0083873aff3087310ca8",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_07_2_v5.txt": "922d78fa18efc65d234ecfa920681f66186ae0bcb7f288f0ec3410baa44669d5",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_07_30_v5.txt": "b35b11772e0ba260e9473250f7ff8f9819bcd63272a6c486d1e53f0126d6df36",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_07_3_v5.txt": "e05bca0a2b3a1292d2dc923c3b5eb365c948a4f74dbcbd84baf9cec4bf9c3211",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_07_50_v5.txt": "4f0fdc970a7fb8f99fd7534dd784dae4b5bd676a31e7c8bc1bda873a8bbe9247",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_07_5_v5.txt": "db95cb832a847812f5e6415035b79e9eae9a3fe9f013e29594387591d2bb1170",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_07_60_v5.txt": "3bf54428c357b61ed0fc0e3a2f65529d1c1e92ea77c3ab4b6225fe2e13677de1",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_07_70_v5.txt": "9abb742d56e325c0654b090e003571d52e781e6bb2d3592d1c78174a4981178d",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_07_80_v5.txt": "bceaba40d51a0f5770809cdd1ab1a9f2b4444ffa7bb8512b62a29c100bd2b4b0",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_07_90_v5.txt": "864b980ac8bf6df4ff69aa632c65f81d7644558e157dce6e2c3b80d6f99cccf7",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_07_95_v5.txt": "c0706a97a58c4f07d382c4183e06ffd6813fb819f55709e92648235c547bbbc8",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_07_99_v5.txt": "bd3bcb9d8779cde357eb945b6ffc311d163fe62cbf8e299a0a08aaec0b447ae8",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_08_10_v5.txt": "e13e1373f669fc20282f4781eda188d1192f5ff07b935be08d4de3d2ec8044f8",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_08_1_v5.txt": "f8a2b0a61aa86834f2e9ffd176d414885c50bcdb0d46d22b8f551684568d52fb",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_08_20_v5.txt": "75444269fbd7e4f6521d33f73a5f84be02e752c84741fe66ef9c7754c1b1b6ce",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_08_2_v5.txt": "eef146f6b56bbd8151f64ac2452154d5ac1d0a1fd2ec6221f90df8b8f400054f",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_08_30_v5.txt": "6e477d096e84b1d08033ad408b402d57bb852ac016dc32adefeeb885f9ba6767",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_08_3_v5.txt": "4d733ebc19a8a27f402cc0144d4be43d84f558f2bcbae108158d65d8dd76485c",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_08_50_v5.txt": "28bda1285f5bd9727da3036f39f7d0a86028e86989d344fa1d6dfb1713c389cb",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_08_5_v5.txt": "946ddc8551978e1f7c4581214adc789d2946270992c1ecd3d53e51898143dbd7",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_08_60_v5.txt": "96d06b501d9c4285adb50f422409c4d8b3161a79022207d28fb8384aecf75eec",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_08_70_v5.txt": "15a073bc29d738e35e13051defeab7b4136d1985e2bbdb96614a6493b8a18483",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_08_80_v5.txt": "be762b69041b33b6899b1cb409b496d971681e4dda0bc1dd0bd413134b6ae34e",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_08_90_v5.txt": "905dd1f81d777ff635b4af42682c40d28240ef64c6be59db9625a058d795835c",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_08_95_v5.txt": "24550ff061dd2c1dc380c6880bafa364598808539adc04be4d40f7409c927d50",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_08_99_v5.txt": "e4cc9eb29fe14c8ed12d5e9d8e3f3e7909375fce0e796f6e5bc4255590294daf",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_09_10_v5.txt": "8b23606fa51c8aae75207cb86751d1d1325007e7ad5d805c689f4ab6d249ef30",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_09_1_v5.txt": "412443d86726fd5237dee8707230906ad543892ba6b2ee6ad126a992ef14cdb4",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_09_20_v5.txt": "2dba3eb21bef9d43ef0ef5fc8ac41291f068e66bac11e478b703f2bcb2281d86",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_09_2_v5.txt": "cfa2df5b111fbd534ef7eaa9e2696605a2edcf866b4e97fb535225a7f6544d04",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_09_30_v5.txt": "882e0a74733a2ac9dfc9fd4ce2ca95809afd3235582c4d67c76f87448d0d1fb5",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_09_3_v5.txt": "e72475be135697530c341282df03bdefb1b67330aa6453f0f1daf0cb38f27816",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_09_50_v5.txt": "50eb8f0681e81fcf1ee744b8e276f16d499cd0599455ec39bc316d6fd8edb330",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_09_5_v5.txt": "ee93cf4bab9788977208e84e335cc10fbb0f9ab91e61fdb9723e39a47ba65a24",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_09_60_v5.txt": "0329cc7215b686f29ad0bb60d6fb8cc7b8eb5ee89f2432f3d084cb521c60eb6e",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_09_70_v5.txt": "c09855b2997e6b0f0ff5892f00b9cb26501a4f71c55f0f602c54bcc8be691911",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_09_80_v5.txt": "0c59364ecf2be89e203ed51b38165997232c600eb3651af7e9c947bd3c4eea29",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_09_90_v5.txt": "5d4f1be087631dd3a0137d468221a9251977e56b4ad42518ca6b796c77afaf9f",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_09_95_v5.txt": "d3d89efd244a07efd85a5a1b461f7ad182a0e3ae34b4f5cbf5ec80847143a227",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_09_99_v5.txt": "607a9224c59432d010dbe2e899d3fdb8bd269ceafbc7c5f677019acdaf8de85d",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_10_10_v5.txt": "74b533f93f25b6a24d150b3c2bbb5989ba3b04ecdc3d86ea4346f92056e1399e",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_10_1_v5.txt": "c3b604664d98b417e830c54ffab750388e5c7b63b3802827573bc4a3db1fb5ae",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_10_20_v5.txt": "85e3543af1c4c4cdb144fde7199aa2ea243c8aa9c7ff0c50b699ef2781706428",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_10_2_v5.txt": "b0e95371df89e841280e890ba095aa1f0e51c4ea1a420f9727cd6bba704897c4",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_10_30_v5.txt": "ae2f8c5454da0a183b3cc96344f146eb259381bba838c6d3e23cd6428ca0d19c",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_10_3_v5.txt": "5d7cb7a451d88bf39c2cf407c34cd1f76a4b76fba02e6ca9231e37d28833a296",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_10_50_v5.txt": "4751a771b175a0d1e6169bb532fd85e8136a4b538ae75255bf471b2d856cf201",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_10_5_v5.txt": "05f67ee06238c10f632be64d5f530d52f884715b0ee3cbfeffae0a1847b77a6e",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_10_60_v5.txt": "11dae10df394a16e4deb93073a5dfa2d084224ad722d1bbc8f3697854361b184",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_10_70_v5.txt": "0599c3c36c45243e134a2fbc49bbc573a6f908bdc420934faac43ac6d91410fb",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_10_80_v5.txt": "09c329595b6724fe01038ba763d22d3b041976fb122c194a2951b70de58df837",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_10_90_v5.txt": "216cb81cd783c894ba0e25e38718819195608fa177c86704d272810b1ba02036",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_10_95_v5.txt": "d0d6d8fe4db9fc0209c690fa672cc23e20e60e2d7874f9c23c8906e68760798b",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_10_99_v5.txt": "399ad05cd7e4d7506fdab0a6dc93d28a230fe6f6eef3a2b14116975f260d473a",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_11_10_v5.txt": "bd77181e50bffc6d34cfb33fdb2b4053ffea2fd83977f4cb234c01479aa573fc",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_11_1_v5.txt": "a1118e4a6d5ecd32d91a7670dc1d3ce00b9c59b5b05add46f19ee3eabdbad78c",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_11_20_v5.txt": "dc3e3fee29cfd9ef2a6bbceaf8be6f63a90ebb51c8a4dcdad8fc7b69f38ff479",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_11_2_v5.txt": "18e77302c5bb4d0530bba1f5a5aa82c2a77936e76fe3f6ff8dbfffa97e7cbfe0",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_11_30_v5.txt": "fb2735b7028c1dcddeb15273c9ace4aa9bf4c5311839b147d7b7f7969531e789",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_11_3_v5.txt": "23401a7f579830c505cdf4f90e024f0b96a49eab277067eac944c4056438a3e9",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_11_50_v5.txt": "fe97f554fb55904919c50d9be33b30fbc2669c95669dc9f93d07a3da17bd0aa6",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_11_5_v5.txt": "eeadc328077ed72061576e1842cf00a216ad652246f583199bc72636a3a1ceb3",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_11_60_v5.txt": "7b4e696a999e67738a5d670f980efaddb8ace101bed84014710c639f67164c0d",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_11_70_v5.txt": "abc3b9ac8ae7dc50a1aac76b0285fd48b26b6c64ab3be4e6a8318135d77a0942",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_11_80_v5.txt": "d2bc1f53f3a5844ce87f37559941d82ebe4bda548494911018ef1e3708771581",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_11_90_v5.txt": "d8dae9c6c5b7f97deff6d4ba117fa217638cc19000f90163aa5e56bc714fdb6d",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_11_95_v5.txt": "f9b49f5032245aca2afc0363a26c809a9e470c659acc414b2c04cf3a7df47fd3",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_11_99_v5.txt": "007221039e03a707286dd652949b4b850218e8ac2b70303c05f8b4c47f4f8a67",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_12_10_v5.txt": "f6c8d9acff964d4fee07516a34c2140f6c6aa6c28d701204c91b55ab4528f4bf",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_12_1_v5.txt": "a13a043ed85a571e278d18829c844f173c2a06db4b9d3a3ab9fc9142e61658a9",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_12_20_v5.txt": "12f3e91896a161f56fedb9498b8f5157fea3eb5d01131e4136599e00cfbf519e",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_12_2_v5.txt": "6a02bf84fd4649e2b16b9abce7738973384e6cd96b3ba3f96bfcd98442ca46fb",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_12_30_v5.txt": "01f8ff06b04203b93e09f0b64a8b6084b20406b53c7cff1c40685b1185ceedf2",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_12_3_v5.txt": "d589f8346f98b14f61fe2fd1f4e6c77242bc5dd3c19b9b3f6fe0109d223d3f49",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_12_50_v5.txt": "8e0ff4cfe13f08ccc2cdbf4b743e896acb2700b55350f0681809aea6a91e416c",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_12_5_v5.txt": "d037a8e0548529348ca7e75a06e05944ecded4d52c9a273e660b98ddb6374fd0",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_12_60_v5.txt": "814c78a11d15be8d8d7887eab3c0fcf0a61da93fa32f091121decf1008ed153a",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_12_70_v5.txt": "ad8061d1a44ad70e6b68b3ecd6caa5e8fd9d9cbe20c3eb2e2be1503220a60b01",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_12_80_v5.txt": "14f4dc24b5d2f9c39c28781b906ec946c7939ca9c8403837c2f53235c794a3de",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_12_90_v5.txt": "f7044e4667e988a7355d1e92da52fa5102a35702a93cc284eaed2683e895f468",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_12_95_v5.txt": "b0959503dcaa05329238c35bdab69a360be46df5c2bd1118e1b6945c9a9033a2",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/V Monthly Maps.zip/V_12_99_v5.txt": "df2d02369064ee79cfe1d20b019e5705050cc2e36a0f52a016db6d059a0564c9",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_01_10_v5.txt": "d39867ce269c17c91edea1d7dbf2f5d21e219fb54f6f07fa001e6437f31a0bd9",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_01_1_v5.txt": "7d5b5d6af11136d858cc58c9b42d7f5df8644704098f5ca417b58eb68f5a4dfa",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_01_20_v5.txt": "84b0d0a249acb6e1462124d33ddddde4b88e30164c8f579b50a787695558e684",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_01_2_v5.txt": "8c774c3cd8e3d7c2693ef264827070bdbb96c7525acf525127842508b3430c68",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_01_30_v5.txt": "515a7a460d023477117ad38c651f4a7f0f3e4c3f9e6eadc4ab9a3d74f4b2e882",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_01_3_v5.txt": "a739917f99af15f60123111c3d84bebfaa508774393ca622b01346282202b78a",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_01_50_v5.txt": "fabdc9c98709929c73dea21a657e96efc891d433a2ca8d5e2e3c3db6b2b32b91",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_01_5_v5.txt": "120f42aad8fe00c2e50efa1b2cf6b186f52da18e23306e257e63924ed75102fa",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_01_60_v5.txt": "814ec8cf923cb49c233877ed8fc050af6a79f5fae3a367436e809f28f0190387",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_01_70_v5.txt": "a29383f78a0fc2fc3722b6a9ff99fe9cc8b7e84269ad61e4a71e9cf7f0871eb1",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_01_80_v5.txt": "85369f6199453f57e2a60c863cf5e59a6658e0e9b659e5f6a3c58c4160f5c825",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_01_90_v5.txt": "c930b653406d6b131940fd4764b3e2fe30c5948725edcdcaaf6224309740fa9e",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_01_95_v5.txt": "bf48cd4fab4d493dcb4f90c09e0cfa7999c5b1350c107fd917493fe49c83a0d1",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_01_99_v5.txt": "43ba22c0ecf576f0f2fdb56958f26adeadd3f00378a766d3cf2dbccc5bc4892a",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_02_10_v5.txt": "b88eb2f50ef856fa390bf3233c1970d534f17fce96799c8adc092bd99018711c",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_02_1_v5.txt": "77f3356633c4cc516875c134f50bd3fadf8efc53bbccd4742c3299fef953265b",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_02_20_v5.txt": "48a9ca3d0504ec94a4d6fedeb161e94e1883020aa0df151a9ac129dd99ddff15",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_02_2_v5.txt": "cee5cb0ddaa28388907e6bbbfb2f8482b195d50889fcb8b65709a7fc23adf39a",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_02_30_v5.txt": "d95d92006052ba99469410a17281ac74c15a3863de647402a74d3854e5df40b5",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_02_3_v5.txt": "6ec85f1f0f0630c2c52cdb8e82e175b21e92b8322f0fea18db08b7a0e92471af",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_02_50_v5.txt": "bf8998a7fee2bff319140fd12795a6261d8fb94e64d8de8320d3878d6a9cbacd",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_02_5_v5.txt": "5aeb5b052eabf70a31edd76f365d46972857c7932c54d735747fac5740e6082e",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_02_60_v5.txt": "84bf5c6cf83b765975ec0432db000b0863b3fa73cee7c13cc28a21d3338dbb97",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_02_70_v5.txt": "8d0359c6f9610c32ed32d1194c2268a207426f36ca321f3d4c49235224574e97",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_02_80_v5.txt": "026b4d0e7edb60f8474a7aba04504ad27240dac4d1ce08e3b9dbc9a024ddc92e",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_02_90_v5.txt": "eb4299d68c33c43fb0260b48a1c6c32e87bad32f41e2aa50c1484d77f09773c2",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_02_95_v5.txt": "1c9a013f0365f8885745b720b77c83728e3ce4a9ebd4d755c31e5331f7382c1b",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_02_99_v5.txt": "983ab37e60bcba64dedfaecc8a82d9446c28de908f4e1760b70ce5b1f520ca1e",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_03_10_v5.txt": "b616995bbab1305652b78e799785f598066e6f972e1eaac8cee10ebdb0fc3d06",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_03_1_v5.txt": "4382f275431e7a5ac31fca9f6f246edc4d28ccb3e5839206654496c13dece109",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_03_20_v5.txt": "6846a358240518277f379c834eb6b70dc755c993ce4a331d58c4410d61481825",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_03_2_v5.txt": "e78e425a9f736033254cf187e1954e5e454a951dce4939c4bd7673a37c22943d",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_03_30_v5.txt": "7da590c633ea438294bfb124b30496833a4d6b5adaf99ac73d5604ff929d4317",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_03_3_v5.txt": "4fd999799c086b55902bc4e89b93cc0ce176750dcd509bc9567e24c9f6c1415c",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_03_50_v5.txt": "932bf95c3d9b58f41265231f8e7264a9707bab3c54518c1f8370b5b02460a78d",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_03_5_v5.txt": "87b5b3a6b11b588f022755253793159c623f3c138596d98b6729328430d03f05",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_03_60_v5.txt": "3c335512412963c6754504a56be68b885a0479c3040b7b0ff2a299608445477f",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_03_70_v5.txt": "24bb7a4e779e271fa2a28cbee1e40186627ca86bf7b5fb90eab63369d7eb1f05",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_03_80_v5.txt": "bf1d0c05b10e8127bfdfe734a587ad7338352ded4bc85104207cd34f6e3dda1f",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_03_90_v5.txt": "586f951edfcfd413b03d0155dfe2b1bb0febc7986349dadcc5a281b00ecb7479",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_03_95_v5.txt": "b64725a607af11c5c50d9e8737864fb5ceb7033cffe92d3f3ff194293a3cc262",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_03_99_v5.txt": "ae0d881aa68d9acd634db7af1080e61cb43329fd00d46be1cc7672e5a04fd420",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_04_10_v5.txt": "716f008357febdad5a0acc88f8db4d29f1a75a934a172d8fcf8bb18a4b34729a",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_04_1_v5.txt": "744a4bc11694fd355ca19775d82ef165407f62c11cfe9b180c488212dae05dbf",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_04_20_v5.txt": "095e5e1e6ffd8f1a80393bebdccf19220bbc4844c473494d89636636a2efbd2f",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_04_2_v5.txt": "cfd8371cc9cc55d2c032de383b741c0188eda42cf22a9cecf3c941de1f4bc6c8",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_04_30_v5.txt": "4258b48faa673a56b1363e47355a29d991b8b01eb99c81bf173d4b3bd874c493",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_04_3_v5.txt": "b23ddb9f2c6d09630d5ac716c1cb84dd1a9d756b314a25bac5bc9c5838b6e364",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_04_50_v5.txt": "5baaaa010d1b13bed8b1e2cea4a0b7c95defe96968e166e22ec42e5582b43e42",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_04_5_v5.txt": "849b76644ff4d8b2a842bec4fbe432c78fbfc0c609e82bc95e187b1fac1a7ae9",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_04_60_v5.txt": "7819277eda7cd16dd36b83a42efc7f7c48d832e5cadf49b2786570003ffade8d",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_04_70_v5.txt": "71d25409d709f582d95e15bc9bd698b0a790d62fc133ffafbfe0bb14cc5bdb72",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_04_80_v5.txt": "65a572455c5aa6715b27cb40b2c182d18f6ce33943a41b9192c208a814378ab5",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_04_90_v5.txt": "8323d7cd88e660736dc7a4c8d141e73dbeb701a6a6e4701fe9efafd79098b4bf",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_04_95_v5.txt": "c86c6310266c71a19aa2551d9903c669507f29d2f1f3ec52a88eea15617ac499",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_04_99_v5.txt": "c31478e0b9236bc8c9b88ffb8fd1b0cad4c278f9c6460bc4551af674090da31e",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_05_10_v5.txt": "34a221289d804f7776e5881541ba72fbd1af509e58123d29fd8e1bdf76bf7b45",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_05_1_v5.txt": "3f26708b7b337eab57ae41feef5c0f80046380c3785455312760db595f57ce96",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_05_20_v5.txt": "a820495e4c6d32b3ece42bd5b6654eee4b5148a7250f76abd8fdc82c8ba254d1",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_05_2_v5.txt": "56f67e1087735fe1e22a6b721f1e3561fd46408674b19369fc6e47fd9d464066",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_05_30_v5.txt": "e078e0fdd9e45e0527dfcc6da5bad776ba420d4636adec1857a7be8e1435cb59",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_05_3_v5.txt": "1830080886c4499c366891de4286bd91fd63db09ed8fc338259311c98c76512c",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_05_50_v5.txt": "f994e5bf1b2fb86bac50ca577f14fe28442c4e346692deacf1eb31ae24e7bf4f",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_05_5_v5.txt": "f8031ac9838a1aa392f8da2094f50c8a3fb9d191a960abe47e6a130ed9758d1e",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_05_60_v5.txt": "834dd729e0be5e7787e2eba9c5704e91c17afe88ab57afe62a5539d37e61e462",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_05_70_v5.txt": "b8e04ff7d0a7522bd15e2d87fa82cb0fec5a87e78f6a578eddaaee2619a38e9b",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_05_80_v5.txt": "f933cd3fcf45b045950bafe20cad2361ed8e276814aabccac633f259163e8ef5",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_05_90_v5.txt": "3dbb4b2c1409bb2f66cd56106411e9d613c285b4ec93729da9f8bce72610b036",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_05_95_v5.txt": "df91e1afcf1994968ce892bb2f857dce1f7ce17119af6caf1da981e2cb00dc4e",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_05_99_v5.txt": "14d78948727ef31dbcc028b04b73cb4c85a4eb0fe55c7ebb440570403757f935",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_06_10_v5.txt": "fe1558cc5766d861b94b2b8e9526c8316b74843bb6b8a4bf9224d9c1645cef03",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_06_1_v5.txt": "676f770ef02ea4ebabc2e607df970bed3ba817a316eca0b0d4877eb7faf58a29",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_06_20_v5.txt": "5b3db790e14fa6e2b832b938520718193baedd21cc926806d2df642e56dd99a4",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_06_2_v5.txt": "cb26becefc48d97f2392c842407206891511e850ed1f30512e0e8d24629c751e",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_06_30_v5.txt": "d05650e2b5ffc3c92bed0f844172202c77a63014d335067230e6943a16973f10",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_06_3_v5.txt": "220668f55b2ce39aabe21c4b05e62799e6f5561e9f9b7751011186fe6a3ae7c1",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_06_50_v5.txt": "40229b9f5571668bce78c614f29421ed7caf0702e61a1af1c4cd50d0276b6c16",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_06_5_v5.txt": "ac6abab49e1486f1719461b8c54f0de0ddaf19ea733ecc20f742c21a88a4231f",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_06_60_v5.txt": "5c7d5db309b0f17fb6754cb544e5a8cac6153f9ccd64a2aae5ef848245bd6780",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_06_70_v5.txt": "d3d6504bba630255344e96fb22b5821152981eb033742fa914629ef5159af2f0",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_06_80_v5.txt": "a3c5f720f412a76c44506282dc8232e6f3109bb9b50c283828a67e9ca3b4cafa",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_06_90_v5.txt": "3f9e61b7b2cfa2f44a1f873d4fe024d9aa687c52fcb5755ace0f0251d9312d33",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_06_95_v5.txt": "667cfe5eba23ffe37bd9764a5cec723a2de5dfbebd8a63fce68e932400e8cfc2",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_06_99_v5.txt": "9dbe0d84c98e5bffb7bd45ccf572790bb9aa9ac041140abadf7873392d8195b5",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_07_10_v5.txt": "e81931bd4bac0d87d1672e08ade5635d08f127eb49e8d3a1bb45b084a29d5764",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_07_1_v5.txt": "f84671e81f5ae52ec162d8a83373e3c3357610fb48e2fd80223bca98bfd79339",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_07_20_v5.txt": "4289b872dea381f63ad301cb0af7a675c3fa6ed12e27737cf9d2ad50d348a2cf",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_07_2_v5.txt": "c7f236caa1fb4a9caa9c0e789d7515644b9072f20e8d3094f312f800bc9a99e0",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_07_30_v5.txt": "2fef818096aa54543dfebc9a2f3462af9ad45be1265348c0f7484a10714dc2f4",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_07_3_v5.txt": "f149b111cda82395d38507cc062a2b4efe6147ff1ebbaed9d4fe8f375ace2c03",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_07_50_v5.txt": "b3a03f63ba4d839f9dc738684580f11b289626b75213b94e99c0b11411c29969",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_07_5_v5.txt": "55c4e8ed6640860457644e65326e10b62ef4a15295f11857fafbe2a22b814d06",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_07_60_v5.txt": "79b3bc8139bc753b85a19f6d56f724192234b7068965adc99eaae85c47114874",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_07_70_v5.txt": "d2de80ed9cf1626d8b91c08b56aaba111e6520584005f011a316b1a183957746",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_07_80_v5.txt": "a3be7e9c5fc7a7a36735f6838b1850e945fcc928b4ff6eccdc314a993918db07",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_07_90_v5.txt": "361c8b5f98707d64b36e93a307abe7dfd839cfec8bc40a9172e7516fa7109c35",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_07_95_v5.txt": "9388388c60993a05f37a8943e8304fc663c2a76ce2cd7290b46402c7f0624e53",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_07_99_v5.txt": "e87b0dc3d99d90084077a4c826d69ce0eb62aaf1ca9c007ff601d22776fcf058",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_08_10_v5.txt": "32f62fd5185fe010f1565f9979ab138fa216eec48814f60544842483ce4074fa",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_08_1_v5.txt": "cb4548c5ac7c1b860fc265f9fde61d31d9d6030d16cadac5b0c684d74c973572",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_08_20_v5.txt": "d63d8fd94b43f9a2c75e5135e983df113f919202ab4b9ee47f1684b6af97a69f",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_08_2_v5.txt": "d0168f4c7ac7a21a5a5fb32856544abf81fbb19a54eef3caa5b241b891563eb2",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_08_30_v5.txt": "c2d0d8c0eec036914ca7a776366ab71cc436795b8d276cf052429e3c39c74aef",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_08_3_v5.txt": "e8b6075be5345d71927a6d831940e131c1bad1930d80fff5ce3b5b9458faaf42",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_08_50_v5.txt": "51edb49fcbf45e7cd4ea22b93b71fab1f82c4c83fa85d8ab5dd4ac29637494b1",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_08_5_v5.txt": "d2be9d41ae5cd488e59891d2535648fbcccf52ded0214bce7ec1ca2b0f5bb378",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_08_60_v5.txt": "f816024750f2411875101ecc13e01ed5a15d96aca8805343f4ac3616be9d8dcf",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_08_70_v5.txt": "d8b5ac0a34981df81f5114c97089f2712a8ea85a7ecf2f8bf75b5ab693357b71",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_08_80_v5.txt": "5d730eb840826d5515a464acddea1a5676389852ad28b113a2ed3132da62a1d1",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_08_90_v5.txt": "8a3e8edc6997d34e822ad1443554317e7e3d96bcdc30d7a701995c3feb5d44d2",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_08_95_v5.txt": "d41dee1d91c5e362f449d3ff6c3653e6fee2dce71b2404eddafe94ca01c3b2b9",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_08_99_v5.txt": "f2e838aaa0c2b66ee0e5a6e5b70e777efe379b169b8b955394f962270e762959",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_09_10_v5.txt": "5f7bf39ea129aed4c991660652e504c127ba2429d35fb57c7a0a11128140950d",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_09_1_v5.txt": "5f84056fb740d0fcc4010fb276de797d12016d93f7f9cc45849fe9f5ba70704b",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_09_20_v5.txt": "654ceb5f42c19094f36ce7fa9d4e794f87bfbee114522537775475518f070bf0",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_09_2_v5.txt": "52817beea1098fbc99867f6c9870fdc61b3fd4c911eb4dde51126ed056171465",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_09_30_v5.txt": "2e717f2ae8721d684bedd1568866d8795f5de9b8b1ba2248bf0050b3800ac2b8",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_09_3_v5.txt": "2a009c120baaa5d2bd149a1eb091f330af2323a2e591da8cbaf97f105bf0660c",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_09_50_v5.txt": "eb7467deb97a310381536858636548de650f3691e585ba708c54fd8bccf287c8",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_09_5_v5.txt": "6c26493be2cdeaa1500d4244bac13a80e74d3c6edeede5817eb461cbe5af970b",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_09_60_v5.txt": "b09339dc4ddc1c3990d9bd46eadc548e3fe68ab7e913126e86ef648396deb567",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_09_70_v5.txt": "df4d9c8bf0c6dc7260a942d400b476d48db625493a83a51365174052adb5415b",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_09_80_v5.txt": "2a1de3edb54be839c6ea5718ce70b8dd78c870f910a635168dbe0633568a12dd",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_09_90_v5.txt": "f667c7994e17ad66d758c612a7123ea94fccd750612556c71bf8486d231bb837",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_09_95_v5.txt": "55d94913d3ff2aea327a5fede8c2996a7ce98fa8018c67638dd6f06f59cdc7d9",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_09_99_v5.txt": "ff3c005e3292f72b8213bd669778013a6b93a536066d920c8839e0fcf8d7da21",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_10_10_v5.txt": "cf041ef822d6b638775c44f47ef818b73fd010db8e12d4965a705089cbcae132",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_10_1_v5.txt": "09cc71a8d01d18330788fced6cc48f36b4409337442f1ef2b5eeb74e05c583fd",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_10_20_v5.txt": "0fc2db115aa64db3925fed36a13833640c42999acc0fda617f2c804573d8370a",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_10_2_v5.txt": "ff5ab014076e5634096cde27c370f2b6f9fa4429ce2d990b46fb21ab5bcd81d0",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_10_30_v5.txt": "88b133907fab8282a26dc8ea0eca90eba4b211d2930c609c0919f28c7fb606cd",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_10_3_v5.txt": "5ab093dc174ecfc809aee8bb69b534823d32bd969aedd0dad9e0330b00b21321",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_10_50_v5.txt": "aa41bc96f59f632d55b3ada55c7453181a5414c44a68df572fa2740648df82d1",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_10_5_v5.txt": "62987e65311deeff2dc76d1c6bf74bf6812e341e49a5e90d1f2e99353a78c35c",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_10_60_v5.txt": "088b096daa6224a3495b08e29f7155d905bbf8cc5c3c13ff980062a4a251d804",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_10_70_v5.txt": "9a332406660fef3bfc6b44cb9d504feee98211bca5fc18a89b0ced53903de3fc",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_10_80_v5.txt": "187acd576a09b89c9d75a370acdc3190c2826196d500923067f460fbdcfa0df9",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_10_90_v5.txt": "016d0309a85c79167e6ba925a6e4f867fbacc9f49125e9d4e40f95ebb470aeb2",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_10_95_v5.txt": "55eb59fac883144a77ee4e8627c13f1245e94431be72146226d9a5d2b4fc5d5f",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_10_99_v5.txt": "8b60a7590d69639a21950a052d63ba0aa8ec9cbbcf09c8aeb40bf1f5ae15109a",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_11_10_v5.txt": "a64816b2351da7daffadb8348820dc5bb904cad9a8b5adf5375edf38983deba3",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_11_1_v5.txt": "ad1ffc05cc7375831ded7f6a77015bba6477e3df3f89a9b2e8eb8b27e96deb09",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_11_20_v5.txt": "14dbfe073dd89df19108e254001f8dd30ee2138c208bc7e079e30276fa876095",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_11_2_v5.txt": "bc8f191f5ae1265cf558c77c0a70b0ccf3f5f9f73d475424e16bcd442a488054",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_11_30_v5.txt": "da79791bdfbd73b4563e7f73dc58dc4aa8be55b4037221969e52d0ddd42523c9",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_11_3_v5.txt": "16a20c6924f6fa983f68d5eb45b93c5ef03d45fcda3dfce59e8db4908ee1ea95",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_11_50_v5.txt": "4b77011dab4d6fcf2c68463f17d3fb4262d317a46f67dfccce2a5dfee55e54e5",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_11_5_v5.txt": "fbb0b52360b7e8592adcb44e6741f71ab565042470bbb8321a28a7afe53495d9",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_11_60_v5.txt": "7214b4cbc0b5550d50fbe11d3a3720cbcee50899662fc15d8cad9a7258d645f8",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_11_70_v5.txt": "94b0d6a419e425054c2b62513010a267739bcd22eb676770e7fe12fe26a4efbe",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_11_80_v5.txt": "d986734e2e0ff7dcf07ac2763f394adff927cd20e59af18bca825f8e5e228aa1",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_11_90_v5.txt": "31927990477a6b8849f211c6fdfbc75988bd86883f84ac513f9aac86e1c4bf40",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_11_95_v5.txt": "379d1839333616e0c438eb3a7d3124e74a76dfb39ddf3fc5ab3d41a1ed576d13",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_11_99_v5.txt": "b2fb5b523276a0ca296622000a1ed5b14c6a753ecdf77924c679a408fda6c50d",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_12_10_v5.txt": "20626a88b4c5172ac1be820b27f8eff7db0a4760f72bf5aa7684971e25152cba",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_12_1_v5.txt": "b9c40260b0a436c2d85a33c0dc673571e11e72704dab9b4408bd36a64424dc73",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_12_20_v5.txt": "9b8510e3fcd6d75c51e697d0595d960c95a5b5c4f982fefffc23007a2b97daf4",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_12_2_v5.txt": "31daf3cdaf52c32cb0134a705df34a93c05520f490c49cfca3486b35ec0b2f51",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_12_30_v5.txt": "bb5366ccd6bef445f2d4e01e44f02e0f215d1f921a337ca650c4414bc7689834",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_12_3_v5.txt": "7344b9fabda937650c9deff4d0cbf32c8344c6924c4b12ed1574da0a5d2a92f4",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_12_50_v5.txt": "967456736867695ee8ffefd9e66066e270daa561d3eb125fd8d5939a19d06fc9",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_12_5_v5.txt": "cb8fde525fef8ee867de43ebef5e5370683244247f62af4fd6d7abe01ecdeb0f",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_12_60_v5.txt": "9068aaf9dc524b4a003a18909df4c2739b211b36a8f8d0d7ff5f390dc188cc84",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_12_70_v5.txt": "2591f545e6bfdd553aaaeb4a9bf77edcbf043e9c0ab6ab46448776a93bb68942",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_12_80_v5.txt": "c9070bd19d319ce86631f3ead48d3f0fe0f0d2124c0fe5f825bb06515eb2e62a",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_12_90_v5.txt": "6ddae83b7b1f1d28f31f636d4a59fcd16910b612993111e365bf7042c433f8a6",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_12_95_v5.txt": "0f84bb598aad4e99eb2c4d8a5601f31b4b7c998765b205e94d8e5af5fc1bddb1",
            "P_836_Maps_monthly.zip/Total Columnar Water Content/VSCH Monthly Maps.zip/VSCH_12_99_v5.txt": "8f0bce366659dda65605d890cbefeb1b08c5429a5607b410ba69e31f689ed77a",
        },
    ),
}

# P.840-9: cada mapa es una «parte» de la Recomendación (Part01 anual, Part02-13 meses, Part14 log-normal)
_P840 = {
    "p840-9-annual": Dataset(
        name="p840-9-annual",
        url="https://www.itu.int/dms_pubrec/itu-r/rec/p/R-REC-P.840Part01-0-202308-I!!ZIP-E.zip",
        zip_sha256="b323bf01f0f94d29c4896aec60042950bfbe2539e65eb2e4631aeea29445c81f",
        members={
            "L_001.TXT": "270e3e0946221ca6db7c9aadf1e3191b3940da34409175291858769c49a43093",
            "L_002.TXT": "3d4efcd8ba5f5d7b5720a46b1cf5eefd4166fc4d6bc14d03e226a5d8d1a99315",
            "L_003.TXT": "30f08d8b9aa24a439e8970fabc146cda426fe808116f3d61aa9a0a2c6b4a9c90",
            "L_005.TXT": "3af5084212d96a598a21c491bdb9b6bbe42beab178eb3a05bbb24f3ed3013a64",
            "L_01.TXT": "7f9842356e7386081e9ff264949d10f7f992649a034c6e556fd9e99ade75388d",
            "L_02.TXT": "134d0352b5792fbca7b5302cb9623ba39bfab6e0e0c282a2dd01c62e152fc92c",
            "L_03.TXT": "3aa56b4bb5f32dc68570f4f84c1fd5b38751761f246a241e823fee495b8b9ea0",
            "L_05.TXT": "3bf8657160426608c23a13568cf13288703411dcd8a7a5ea438ffdab020c28a2",
            "L_1.TXT": "f643b71cf469ae2db14b4a7298b837ae8d4953ee42e63ea15b4014e6dea48760",
            "L_10.TXT": "8f35cbf43a9213c1309510e72ad9f34d115d74f62e4e70266d88a22516b80cea",
            "L_100.TXT": "a6e4c120f2deba88ede5a41779bb60085a4292df32f16ba80ce18eec1e6b3f40",
            "L_2.TXT": "277a5b14ed78005ed58d7c51f9bf3fe272ab45aae6a287ac80b8f33ac63b885f",
            "L_20.TXT": "2522491dbf1f1dfe62e5c0d17477537707a61fe0e014a6442b738be2719df03f",
            "L_3.TXT": "5c2a4cbb0de8f46dfe637e34a7e118aa6bebcdfc17bd1776dc937973082546c3",
            "L_30.TXT": "c6f2dbea07ef07835b43e1966a8f4ac23501b856bf240d3c33536fe46dfe4531",
            "L_5.TXT": "de0975514f6934f560e6c653caeaf25e26ccfbc60770e8b083268b8744f5c44d",
            "L_50.TXT": "1606d3ddf016d1cc0c857383526fde1121cf0127f34b822eb5b6be7331b48585",
            "L_60.TXT": "595b88468cb1770cc7ea43e03cedcbd024edc1aee6034e545957db9d5548afe6",
            "L_70.TXT": "247b1ecaf79cdb7b0c6b402fb8d3bba7dad852296b16058f26236daab64e0fd1",
            "L_80.TXT": "c9da58834081d3e9b0d3dfeb1a4b08fb8c62a72f42ad05c97057daff8c857ef5",
            "L_90.TXT": "8c1ba47c7d010e115b049a50239f0c7698b9688cd2009900eab87d0ee205a5aa",
            "L_95.TXT": "96db67e31129d91524057661805eb7dfe8aaa59a7ef94f2eb9a5cd7fd977b7bc",
            "L_99.TXT": "a490d9f35933064ee7be86bdd2f832e045e1c99c2ecc9818595180664b06f426",
            "L_mean.TXT": "3039bbfcd9435221b6f19cff3789241619f8e7c6e50ff612ff0d9c1a06dd5346",
            "L_std.TXT": "8bfc4e8c5095cd0e278193865716b63a6438a3b207b1873486ddba46a8b3a90c",
        },
    ),
    "p840-9-m01": Dataset(
        name="p840-9-m01",
        url="https://www.itu.int/dms_pubrec/itu-r/rec/p/R-REC-P.840Part02-0-202308-I!!ZIP-E.zip",
        zip_sha256="f50c38e6784cafe9d8cfba7090528c5ff5c52126ea20e98a1d39ed12d119ce5c",
        members={
            "L_01.TXT": "a50e85c1246068e7f58e0eb62d860d894528a194f33db40224a7b26bca6ee910",
            "L_02.TXT": "e73215c57d7a23adaca38369a3cb0cbee8221b88648dbbb9bf618b84abb46f14",
            "L_03.TXT": "16b3f4614b49ef2ac9eea68e8f63daafa0c34f5b288385d91ef08d5e659ac15e",
            "L_05.TXT": "558b2ff84eacd383c3cc3907cb2e3dc18a52e9e5c2a4ab7c4d18f4d565ec310c",
            "L_1.TXT": "3882e93dd6f657353ee8596ffe6e9efd06e945f710480676d62c4dbb052d4cca",
            "L_10.TXT": "e3af71c52c27880ab48662b446b386328e41aa53292dfde2131268a2260ffd06",
            "L_100.TXT": "a6e4c120f2deba88ede5a41779bb60085a4292df32f16ba80ce18eec1e6b3f40",
            "L_2.TXT": "17300c3a40f042142bce5b72ad2e588aca55d0ed775b0067ab25acbb929cbbfa",
            "L_20.TXT": "200a3982fa41307cb18506546a01002835f8ff39ef3998fd4a85639386412c9d",
            "L_3.TXT": "2b569f5809e4d99a26ddcec76bfb624ee5f95fe779369746005c2bd48e98fdc9",
            "L_30.TXT": "4cd31b2d2e5195a9bcdad14af1c50371b34e963b5c4f4ac22d1a362d5e44da41",
            "L_5.TXT": "829256c678206d0abb8e9f644a668cb2aa6166e13f1396c316cf740fc931a902",
            "L_50.TXT": "982b09078859e3fc0f373c56bbf2ae9e7169daa8f5bfc9b89ab4ad5c7a5d7189",
            "L_60.TXT": "66d22c9881ce61fab907d858cd845aa03f6e9c859ee83dc79795c074bb50bbb9",
            "L_70.TXT": "5a29aa5a31e7c1e9c2c5eeecf7036ec42422c87e612433ac7496fbd5fa840f7f",
            "L_80.TXT": "67ec64e5431e74a7eb62fb0e6c231516b0509c51c9a6f653557a1219160f9af1",
            "L_90.TXT": "c5b9f853b29820e1e42c53a53819eb79e3db94d4c615ea5a7b45e794c5478e98",
            "L_95.TXT": "58fb0ba409cd104e035bf9057f622dde2806e66ab544b2bc6ec080e15f7aef38",
            "L_99.TXT": "d6c4dee32e47a616bca4361f596f8088b49e890e04918a1c1b96055836e89252",
            "L_mean.TXT": "1c2a45bd9fc339398c092cdabc394bede0701640cf3adbe0d2ca7127ec7b6341",
            "L_std.TXT": "389b08dc451cbbc1174feeb16569a7fdbd946c06a2c2934677f7f0003e2a9ed8",
        },
    ),
    "p840-9-m02": Dataset(
        name="p840-9-m02",
        url="https://www.itu.int/dms_pubrec/itu-r/rec/p/R-REC-P.840Part03-0-202308-I!!ZIP-E.zip",
        zip_sha256="fe573ac8bed95cecc80a7bb944d42859faa4e287c96edfd12cce05639221aed5",
        members={
            "L_01.TXT": "5cd4b10b2175482bd66983892949a61ecd9671e6a18ed637dde94704a708e097",
            "L_02.TXT": "9afbfffc0feaf50ad0c3bac54a0bb63012726755503a5d831e27d3a6b424c565",
            "L_03.TXT": "5906f3a1da4633cef7eaeba1a0cded8c86f354ad9a171a4bd06276ee0245c828",
            "L_05.TXT": "1e91129bd0cf65ed3ec8aa2c7051dc7e017a0372ac39ccfb209ff12e7d5310c0",
            "L_1.TXT": "4b5effe448b718c77c117eb77d402e13552bd2f4e0d9df625b119f6dcd3b734a",
            "L_10.TXT": "2fb8104fded956b23217fc555edf7ddc3d227bd09840306171f84687259537df",
            "L_100.TXT": "a6e4c120f2deba88ede5a41779bb60085a4292df32f16ba80ce18eec1e6b3f40",
            "L_2.TXT": "69e2f4a0e82edb1855cd6151f87cd2b8578f37d0a9cb05cdfee648e89008b8fb",
            "L_20.TXT": "45036e4a4b846c9ed20bbb867700a5cd56c39900b8cc19f7bfb2f3900333af7c",
            "L_3.TXT": "7f96ed6925d987dfcdb814646364f21e2d8a0ca52300a5232aea943fc464d8a8",
            "L_30.TXT": "24158ed9dd3534e7fc8e494e287bd9b594f24d2bc12ffc5a9803e609d137509a",
            "L_5.TXT": "e7eeb9beabfa1b21d2364ce8e8a51517f00003a411e47bd638f607dedd20b1d2",
            "L_50.TXT": "c60a124bcbca796d82e957f19d512e324c7e01404d51552409d53f23937a6586",
            "L_60.TXT": "fb6350eb2b54d6afae74167cd47169e2e7246d2d9d8d01ccfb8e766ed8cd0bf2",
            "L_70.TXT": "1055fed60f2dcb7e9911367808b0bee323dc29e88ebc3b8b78e8169faead3928",
            "L_80.TXT": "71415e79f767f83fd3b24108c7f4413712afe158e06c4e54cce9ec6f2180927b",
            "L_90.TXT": "0777f3118af1abcd5ccb3255532abda6a9b64f4f408c46eea766fa294bd4e2af",
            "L_95.TXT": "928eef535a75f9dd27c60f1cea82b91ac872b796be983e860c5cb693dada5785",
            "L_99.TXT": "7383b519731206cbea55c90e8238656446e01e9ab13e7561ef64db36b93e857f",
            "L_mean.TXT": "00cb6fc0f56316e1941e03960f537c9667b0c49cb0d1642b76b19d228a21f78f",
            "L_std.TXT": "ecd3a8e076c6a4a5235ecee3bbf1ce746a6c7a57c9de1c3d6e047330c4a24fda",
        },
    ),
    "p840-9-m03": Dataset(
        name="p840-9-m03",
        url="https://www.itu.int/dms_pubrec/itu-r/rec/p/R-REC-P.840Part04-0-202308-I!!ZIP-E.zip",
        zip_sha256="3445c12f4e26c9108d1ba5594fe2714aa7fe6a4150e82ec61e0f50adbbd12dc9",
        members={
            "L_01.TXT": "d3e83de90c1cac251f09d00d67da7f4afaf8d871b1f19e91195a9a0766c67d62",
            "L_02.TXT": "7fb084e710e037b2543c9906ec965f0c558158763e34caf3e3cc28f11efa1931",
            "L_03.TXT": "16ad0c5955a5fccdf7b52f923f2077d6581fd68d775922b530161feb85963dd4",
            "L_05.TXT": "e83135ec65a4b11b2e3d6b59a2b59191de9859e6b5933d4f7b93b7a7485dcc1d",
            "L_1.TXT": "2f58e331294e20c43748e4b512c246ccc7737c16991dd68d9c6d37c0847ccaf7",
            "L_10.TXT": "a4359778c5557058c7e77f8595abf7177f51a58b01282d23dda9180d836cb885",
            "L_100.TXT": "a6e4c120f2deba88ede5a41779bb60085a4292df32f16ba80ce18eec1e6b3f40",
            "L_2.TXT": "e358687e4480901ac958c457407342a1ebfb4aae1502ed6d0e1ea84a18c5b95b",
            "L_20.TXT": "c0ed37ae7eef2062214838e7e3fc09c31cfc1dc26580280e0c532bf3414f38ca",
            "L_3.TXT": "843b9088f1b17184c05230d5b48e5bc67cd653f209177faad1423786315623bc",
            "L_30.TXT": "80a6bf913700b4e2bc7521f62743e129634fa79022688f0e60b4cde83de6d071",
            "L_5.TXT": "e277c693b36279ed3b26a99f6245760c06e08efad97a4898e4d7aaa5e96ef9e1",
            "L_50.TXT": "1aabde173e7896b98911989c683921d65d9641d3824590f21ae990bbe72cb3ae",
            "L_60.TXT": "8d2ce8271f51a386bf175e89fdad5b450b722a48756f4e972eea19cf3a8bb899",
            "L_70.TXT": "853ce0b5d282eb52e45140d6b46d7b599f10f2cad413529e4b90d2afab9928d6",
            "L_80.TXT": "a5d8d3cbbf1ad94ecf1a75343bd4d9eb4f8c08e0e3b12188442efe312b91d70e",
            "L_90.TXT": "a53e9e7000139ce652b9450712d60a0d0c77eca2d83ead0ac4e5f3998fc685b3",
            "L_95.TXT": "b41118d6b13afe1a2ede6fb96cd5b73092e68919aac6dee756d1aae30975f5cf",
            "L_99.TXT": "b819bafed3801e3b0e7a367fa611fa475250528eee209dd35b6e12e50ca20510",
            "L_mean.TXT": "04007cba849edee3c95f044ace42e81b15c8a1d8e2724cbcfab284c1c94a4d55",
            "L_std.TXT": "cc21e6db5bdfa7333f46e5430632daf59a75f2104fa8edf3a4f7e4f5e8dd64cc",
        },
    ),
    "p840-9-m04": Dataset(
        name="p840-9-m04",
        url="https://www.itu.int/dms_pubrec/itu-r/rec/p/R-REC-P.840Part05-0-202308-I!!ZIP-E.zip",
        zip_sha256="c5733bb0d48309b3e14989e1d4622aad3eceac4b68d21115a63195c046596c1c",
        members={
            "L_01.TXT": "4e0ca9b33811493c9e5616d54263a1344b401804ca24deda5a192e4b44d24977",
            "L_02.TXT": "ae57b4939654ac218c5ed21ad2030f553025111923224333f0ce6417a329413c",
            "L_03.TXT": "34c38cf4fe31f4def56f99c9d5d9510a80403ed91f6850bd061a6109ef40d512",
            "L_05.TXT": "d9f28a1847949fe3e600e74562cbf279ba0316edbf7730266cca45602caa4d9c",
            "L_1.TXT": "d3fbaf3fd08cea603bcea9b6139db415442410ca63113e6d587669cb411b6e5c",
            "L_10.TXT": "a119b83e02a3126d875afb629aad4a308e0f2c2157461c5bcbb3eb3651abcad0",
            "L_100.TXT": "a6e4c120f2deba88ede5a41779bb60085a4292df32f16ba80ce18eec1e6b3f40",
            "L_2.TXT": "6998f7cfcd5e70386477b4bf58a472eb52c601064c6788ec984c4902c9e298eb",
            "L_20.TXT": "b22916a12c511bd4ec667d154cbd7606e15a675959fa30188cd71a5e4bb9b5a3",
            "L_3.TXT": "5494d3286f6afab9ac1995a9fadf5c355881b51276f6d13478e15afecc4ec509",
            "L_30.TXT": "096caa5972e1cdd5d6bafb1e9632f6d781a56376c19055c41f8757a3620b9298",
            "L_5.TXT": "bdbc511265afc976864e58a61c8f3cbd8a6d7be7252e1656ead6c4368a0eb71d",
            "L_50.TXT": "8a4a90b0d4f9d2109f5389f9c9c7bf66f08ede09583b3953a44758e344b9db87",
            "L_60.TXT": "2a20855549c06e5304ecc9ea7f9dc6e18bd96ff41b97287b005e4d4dfdd1715d",
            "L_70.TXT": "3eb5ffb3112be4ece9efcb4abdce920c6024144be8fcb449a408ccc9a8a760cf",
            "L_80.TXT": "812955b4e08b2017fc7d4cfbbb6328a8367c0e902fbc2d38342eb962a7362f7f",
            "L_90.TXT": "3b29eecf6320e9c0ce191e0a0d269e9416ba4e277d638fe0713420674379903d",
            "L_95.TXT": "03ac16eed003cae09b3be7bfd5c304840194887a8b5661b76ebd350289e96939",
            "L_99.TXT": "1253b824805e6decb2d8cbe5d84c8983dbf16e81a4310a4d48285038c1f7b6d9",
            "L_mean.TXT": "2ed14e733243905abedffe7bc47807daa8caca1836bbb50d9a5a3081e7a62a42",
            "L_std.TXT": "b60f67c7b53ded6cd2321b613e38b7a37572de7c3f65398cb8f90f58ad1e30f5",
        },
    ),
    "p840-9-m05": Dataset(
        name="p840-9-m05",
        url="https://www.itu.int/dms_pubrec/itu-r/rec/p/R-REC-P.840Part06-0-202308-I!!ZIP-E.zip",
        zip_sha256="93da3096a1480cee25775edc073ccd13f6bfd9871132d3625333983c00fdda8c",
        members={
            "L_01.TXT": "142203ee6f086888f17ad715800e7410eb0f9f896700a188181f77eeca3547f2",
            "L_02.TXT": "c94271273a4801e537c6ccb06c5eb8bc877f736a883835ad57d90adc866f89f1",
            "L_03.TXT": "ea39f38517c109547ca756d6a82a003981a99ad8fde3a80c320225e205fb7a04",
            "L_05.TXT": "d16f61cb643982503d76bb96516dde84fae325a37101d4987e6eaecdcb90e90f",
            "L_1.TXT": "a46e4a85e5fb2f219109fcf5dead5612bbf58e0c2fd5901f18f3225fee75e925",
            "L_10.TXT": "4e3c91fbc73ea1fbb3c7f7b30fb3ffc0aff653c3a37c90dae51107868bdbfd4f",
            "L_100.TXT": "a6e4c120f2deba88ede5a41779bb60085a4292df32f16ba80ce18eec1e6b3f40",
            "L_2.TXT": "610bef582f5d9a05889e71cf6eb3fe2e5ebfed3b7b56e110a4918afa2f6f5a5d",
            "L_20.TXT": "7d25913eba3a874935aeb099512d26ac408a581b3bbc863f7b8b3a37a4ec76bd",
            "L_3.TXT": "abb91421f954a4798f1a182fbb7e83292a7d9ad2a44f981a026d66436b73846c",
            "L_30.TXT": "83f72622545610d716a053026bd6afe22deb888c226df6cba80f09bccc1910dd",
            "L_5.TXT": "02735d8412eceab1d22fc2a9d06f00e11126c26fb02d940327ce154e66541a19",
            "L_50.TXT": "b4b9e5789a9d199b0b594da66048338fa6205b2035542a8c4ef47a9917e947fa",
            "L_60.TXT": "d63dee41e8a7d318a09547132e9fc5f3cdbe328d1ed0af1797edab0c2c875f3d",
            "L_70.TXT": "bfab13216821c1ca05d8f76cb2395fc54be5d7ddb4ac476a1450bab5d418b00c",
            "L_80.TXT": "2992721f95d32e3e03814dda624926ab80394c126b0abf2ddc277f001c08e40c",
            "L_90.TXT": "71e291fa076defa422251499e8eaa4b81c59209d2b2d1bc9424c224c4cc3e434",
            "L_95.TXT": "97742ca41de79581cb7f17c5bf52795273c7bb8b74c23d86270c7cb89c561521",
            "L_99.TXT": "dec5cccfb7db18e34c3ecbd94334492edfbc75570205af0ce84f793f141bd391",
            "L_mean.TXT": "b40b3f60888bba559daebcf76a793920e6b94a568f14f3d64c1c3a810b1132db",
            "L_std.TXT": "499226eb3cd20d3b087eb75b9c912b7b2cb1b383825eefb232edb87f6553b360",
        },
    ),
    "p840-9-m06": Dataset(
        name="p840-9-m06",
        url="https://www.itu.int/dms_pubrec/itu-r/rec/p/R-REC-P.840Part07-0-202308-I!!ZIP-E.zip",
        zip_sha256="774f7a0b96ad1a64fef2de1298b897e2b1a9db26ea2512c0417fa0b85f6296bb",
        members={
            "L_01.TXT": "3250c8b59767a86fa15e5b3fe8d293cc487824f36eaddcc9b0f495d70bcd78bb",
            "L_02.TXT": "c297d88126c46db2ba1c0b1565414b3eed078acdc934a7297783b392276d81b7",
            "L_03.TXT": "ff3ff4075765fadafb91e25887c5b94fe564abacbba2278a5609fcbbbf005462",
            "L_05.TXT": "6566ee4f8941759bc60d4cd487133bc2ed78a4c3340b17a3d144ed6f05daa5f3",
            "L_1.TXT": "975ad775ada34b4d86fd3295cf280da56ef75423955f3684bb16215893686971",
            "L_10.TXT": "35bed39d72238c8b08c02d665c9a3e03cbe995944121210121aab2c124ae6624",
            "L_100.TXT": "a6e4c120f2deba88ede5a41779bb60085a4292df32f16ba80ce18eec1e6b3f40",
            "L_2.TXT": "b26f2798b3ccf7fb860f49d8fea8d0e63849da2ae324199bb4e628b1f282f005",
            "L_20.TXT": "bd45d3596c1028b9e2ac7304c9bb0250d5380bb473ec8f308aef636ba09be406",
            "L_3.TXT": "f84a232099bd198265d9fbfd91e771a69c47c2e6638b3716f41efb7fb2c7b519",
            "L_30.TXT": "2c74c95cf87b795e78a93ce278d0b25ee3005c6807c7ab47e3512aea4895a324",
            "L_5.TXT": "e3fdc590e7ec1a3a9be8be1648dfb830b1aca3a437616c1e889d9c6f1e57b63f",
            "L_50.TXT": "0a9ae6af97904ad854eac4872c527ccc1b02819da093f355aeaffd63fab1af69",
            "L_60.TXT": "828a5a5d8da51b8ef5d50f94cdabd6f75d6c14575c2cbcc8c6a9196d03cfef59",
            "L_70.TXT": "5614f5c7f2dbc2df40bda0bf5844d290d245e168ac0d1b756cc783b25d50db0a",
            "L_80.TXT": "b24bc53aec2d00686c667fbbefd36950cf1101e461d515a8b4dea5114ef844cb",
            "L_90.TXT": "99ad416e1fa1d729b2659f808d988e135bbba410df89ec623208fc8cddfbf977",
            "L_95.TXT": "422830971080bea5dbc7b7a9a226cef23dd9efc3a5c0757dc5117aeb0e6094cd",
            "L_99.TXT": "8c625c2c162ea4f4fee72a3b103d9da25fd492c5ef8adaee087b208546546211",
            "L_mean.TXT": "6b7bc18ee9670ec33ace740473c71212e631cc83087caa9519adbe15a683db70",
            "L_std.TXT": "f322ec49697f69d7b2fdf1cf328a51e413891467aaf866e077595aae48341729",
        },
    ),
    "p840-9-m07": Dataset(
        name="p840-9-m07",
        url="https://www.itu.int/dms_pubrec/itu-r/rec/p/R-REC-P.840Part08-0-202308-I!!ZIP-E.zip",
        zip_sha256="b1c643ba86b2b5cb1c6f1d071409f57ccd8c9e89215784a65917dcc53f2dbab4",
        members={
            "L_01.TXT": "209cba35b884828464859fbc89613f5151065cf5852a6e5291150d89af87cb15",
            "L_02.TXT": "7d6672da14d883c9042eb2db7875f95d4cca53e167855e1101b80cade45d67ff",
            "L_03.TXT": "4da973f70f1747b27f8a0c0c0666ab20daf15f8687d1c71019a7d96c1fce8ef9",
            "L_05.TXT": "11997990b5e0934bc9172d031b31b12aaf88663e6e26316e2824294215ae1b58",
            "L_1.TXT": "62519f43a42a592d9bf4dcc6eeb62b212a5cace60c97eb389a0bc833f52c361e",
            "L_10.TXT": "61c03ef35ffdd9d8d0a2906c556be164db1cfcbe5b2be83741579c6f61405264",
            "L_100.TXT": "a6e4c120f2deba88ede5a41779bb60085a4292df32f16ba80ce18eec1e6b3f40",
            "L_2.TXT": "6a1944f5fd4a4029908db888e01b1dbb3bd97b00e41e18f42ac938126bb64dd1",
            "L_20.TXT": "6ad4b6c5da95c196d096415b9ee81507b6e44ec7bd42c6d145c93d0823c5d0ce",
            "L_3.TXT": "0857a9c21779844af847a8927e2892e560a9769d41fb42e9e0edf125c3ede2b4",
            "L_30.TXT": "b810360094fbd8950b8a1063e9f97ee27f1211634c4bea80ffa3756a28916680",
            "L_5.TXT": "b70abddd2b9ccfc0b035584642ef568ab40af8360605944585992b7b09a61371",
            "L_50.TXT": "b831b6cce65a7e90dbc1a7c73ce15ccbf23b10cf270a8202982aa2df0c82654f",
            "L_60.TXT": "be8897147262019013852300a6cab12d3dc2c49aabaf265ed51323b912b07b9d",
            "L_70.TXT": "7c2cce878bb8d2feba27e5cfb04cf2adad5b1a786be0f384bb8a4e92516eaf3c",
            "L_80.TXT": "7e7ca867f7360853401e43c98429b0dc11618d2af419161b05adc28d20e5ef59",
            "L_90.TXT": "11bab2848e485b481c935d903c3bb3250bffb8c1bd00a0e7d089b16c7d14f665",
            "L_95.TXT": "4140d224ff55c4a268db879c1ea44f1ca0d0db36e8d33655555dd0edfd5d848b",
            "L_99.TXT": "697ec90854fb31a00dfb3952b11b242c5f607e5a027981a081a6d0fe74320cde",
            "L_mean.TXT": "48283c368f53a89f64a3fd7bbd2cb39cf147e8b9d47241992e81903b2670db2c",
            "L_std.TXT": "fdee08e428702a27a5f1538476adddcddf133dc9799c7ad74f444460d2575a4e",
        },
    ),
    "p840-9-m08": Dataset(
        name="p840-9-m08",
        url="https://www.itu.int/dms_pubrec/itu-r/rec/p/R-REC-P.840Part09-0-202308-I!!ZIP-E.zip",
        zip_sha256="b60cd2121b57d33aeefe6f609bff4c81a5cd530da3dafef034dc462b5cc67239",
        members={
            "L_01.TXT": "2cab175720e089636623c27e2427e0d05b1a0bac02bb7c36e310800195666c45",
            "L_02.TXT": "40cf7a06298ec788c89dac8dd09a2a500729c877846208aa602b064ca72c2575",
            "L_03.TXT": "ea82bb023d9aab733f8e818bd7a063f4fc8254c266bc176f7616d84b642ef8d4",
            "L_05.TXT": "aff24a8621f99bce8e5ceb839fcef57393220bbb7f4887c717892dfd1a5b6dab",
            "L_1.TXT": "ba46259e5d080228dd0fa8a543c3298c73dcd7d729e450c58b542e9490eaed28",
            "L_10.TXT": "76723daf2805d980ba7cb17c3e9c67b4c1243aebac33989b496476bf0cf99d09",
            "L_100.TXT": "a6e4c120f2deba88ede5a41779bb60085a4292df32f16ba80ce18eec1e6b3f40",
            "L_2.TXT": "cfb190c499537f2715815db9c16274ef4e7b010d254333712c105d4effe1a19a",
            "L_20.TXT": "f9cfabca02cc3576669155e3ca065fdfbc1368be74fe20eb049102cf059c718f",
            "L_3.TXT": "b920968a29c25bcc5dba7eb96d9cdd4177ad11266b90b4b69686313711a72ad6",
            "L_30.TXT": "0766e0aa3f72098b842c17bbe5b5ea5f1075acd742e1d34d45f95c7cb9194058",
            "L_5.TXT": "34ead08004f7b3051cc937590cd71353ee8da0f3fee9832406a1fa0bfa47582d",
            "L_50.TXT": "1e23c80936d1faf19df3175c054539ac1b03ad66d2bdd1fb3ec85875afd931d8",
            "L_60.TXT": "70238ab6e78df96cc241b03e727c4c7b10b57bf2b10cc97460c40067d0fd9988",
            "L_70.TXT": "c22e440b74c4320b4ddaeba9664bdccfd663151c8d6a87150edfb28b774c6a32",
            "L_80.TXT": "83b1c8710d0ff66189f11da067aa8fa702307230ad8b4f043a56402d74111b13",
            "L_90.TXT": "c6bbd775fff68ab8e6eb41693fc42b030ad6fa76eee61bd8d317acbf8285ec21",
            "L_95.TXT": "4039bb0d4c6c2cad54083570f309226f3f5d40531554f1e00d2e9b75134c128c",
            "L_99.TXT": "6b76b061bc6a4a6e46844b9955908342a4761908955aceb25836d1f50bdba7ee",
            "L_mean.TXT": "7bfcbe36840950c5c1f2b02048eb96595e6a02678abe68ece26d045a7e372b3f",
            "L_std.TXT": "c8dda178ddb72e5aa2e1bf02d9d60ab4a4409019a0649f0a3610693238db4130",
        },
    ),
    "p840-9-m09": Dataset(
        name="p840-9-m09",
        url="https://www.itu.int/dms_pubrec/itu-r/rec/p/R-REC-P.840Part10-0-202308-I!!ZIP-E.zip",
        zip_sha256="280c996a5de64ef5c830833321798235af00837943218eb34d3d88ac1c62ac09",
        members={
            "L_01.TXT": "16b7341d88b1a1e4ba9e22c811f4c0ac8a9c45c4a8de75395fd3b4231cd54951",
            "L_02.TXT": "4d1569d2bfcf144becbe4f3020b7bd839966a44f86c7089e630eeefab421d2d9",
            "L_03.TXT": "c05ac7d45f6433bdaffa5dfed541cf18794a323bfece18f7ff8be2dd02d56576",
            "L_05.TXT": "f844838fca41a7e8c491a49278c529c590a779760681be3fd4d704e08ff6547d",
            "L_1.TXT": "4fa556203c619279f6b07a78389c2b6416a45609e3dd4eb448fab9a7da88cc9d",
            "L_10.TXT": "9ce9e91d5ec142151420c5ec7bb40c219f976e1ae563b613c9539738405671cc",
            "L_100.TXT": "a6e4c120f2deba88ede5a41779bb60085a4292df32f16ba80ce18eec1e6b3f40",
            "L_2.TXT": "acde100519bcb6c8d18a93328760c13f162749dcf2db5000fe0c286e4b5c43c2",
            "L_20.TXT": "051174fa7038171dfabc9d71bac0134e5dce32a5f11705b5037c9009d25f1d0a",
            "L_3.TXT": "b9b05ccf1d695c8f8338addd05f8318afe5009978229b7c8fe99ded5b616c288",
            "L_30.TXT": "678de4b8ced1820a7caf41e2478648afd78e636d8c08a8bf1ef4989ba695ec5f",
            "L_5.TXT": "352f1d4374029a64c82947b58566d2cb023ee87ea925910c65ab861939c10dbd",
            "L_50.TXT": "8f85febb368598e6b231637463f90448cc9649073f3f9af21600a28579a49350",
            "L_60.TXT": "ac5ffcac23303d38b7a56c9dfd155d699759ad168efa41e205bf0dfa7342818d",
            "L_70.TXT": "4965f57367b884e3cfcc428fcb3c8f647fa1110b69c447fd7528ce005722298d",
            "L_80.TXT": "092cd0addca18ec1439167ffc562a6e17a3c2899dfb1cda5192ca3b1410078fd",
            "L_90.TXT": "ebbfad3be4a3f62e508b1150db8316277b82af68c91ed7b9e155044cd9c0a8e4",
            "L_95.TXT": "ba08a02292ca4a40690ce5ce51fa4014386dfcafa25493500da05e084c61a473",
            "L_99.TXT": "46f71d0c2a3faed8043ad18f33a50bda0287b0a6cd78db7acb43a9df96c827f6",
            "L_mean.TXT": "aed1731690aeddcf269260cc98d8772cff0347c0446960986bde9436c223b020",
            "L_std.TXT": "db9431bec84ac0ebb254ff5648171b250e0002c7fb775d4bb5a7f07ac6dc2d72",
        },
    ),
    "p840-9-m10": Dataset(
        name="p840-9-m10",
        url="https://www.itu.int/dms_pubrec/itu-r/rec/p/R-REC-P.840Part11-0-202308-I!!ZIP-E.zip",
        zip_sha256="f543eaf8f5a9b48b2f514da2f751ee822c1a59706adb8860b0eccc011049d755",
        members={
            "L_01.TXT": "568153faeddd66e93bfddda04d8b664948a97ea013193f46fb03fb8ebd365cc8",
            "L_02.TXT": "5126a7193f69844fd7aa960ffcf5bcd5ee7eaee3555e0cea5f2c9d866b1d588a",
            "L_03.TXT": "39376d63e6192be857389231bcda396fe131156b4e8a9200315c3ba3a47dc916",
            "L_05.TXT": "51effac7c8eca843f7706fcbdb49c87ab9a05eb09251b94cb6de29c46c3d5a8d",
            "L_1.TXT": "268c73c521f660a6c72ad1f0f785b025fdbb81241e6c50db8f60f6bd88f109f9",
            "L_10.TXT": "37b2ba43a8d36b10130bc4523a8f1d2465c601b77161a77b84e909228b173939",
            "L_100.TXT": "a6e4c120f2deba88ede5a41779bb60085a4292df32f16ba80ce18eec1e6b3f40",
            "L_2.TXT": "e27e38a78a6d3b4e3f1142cc52eda5ddfdd3160ab1a59949cd2121c88db17384",
            "L_20.TXT": "8dd4eacbc9271990e764767b4269c017e1626dd8e969e35dac3bb6dd17abc84b",
            "L_3.TXT": "e9c2c235bdb5f70823673f2e52db627c61ccd883d0027ce049586c9684d2f424",
            "L_30.TXT": "0196651de7f2f862ea0d7d821045bdd0c1e64eb50a804ed6df2a52316dc75c49",
            "L_5.TXT": "9f30975552cdf1c3b3597bc7a1cc58d5c35f1682e93111a8f0d689e253d42426",
            "L_50.TXT": "ab6efa90f27aee553ad50143c479fd0f01e0c2e0492a81bdff51d10b219dd750",
            "L_60.TXT": "bfa17d2cfadb9b6fa21cddbb7113f3a943ed6e2ec989a9dba2c7b2e896aafc7b",
            "L_70.TXT": "a4b7590cab5bd1f171f33a68a92810f51af767d930a7c888a0f53cd478488157",
            "L_80.TXT": "5fc22dab2534258a8aa7a94ec1731cb38c4ba65644fb29db2aa621d0e842fdca",
            "L_90.TXT": "a8a5b21aae34d569d26fcc2af88132e0bd2fa6cb64fd7760906459b9b6a1abce",
            "L_95.TXT": "4ec60b991077aa04661f8c6c15faa040cddf8802dbb9e281f0369cb593e744b3",
            "L_99.TXT": "408fb0db47a4662d1c223cbfcd951846d2f1f9d4cb9231d2b859faa631e59439",
            "L_mean.TXT": "e5de0b88090edd3a3a1915f0e7752b97ca71df1d41d2767ba9916671385a3319",
            "L_std.TXT": "2c92ec7f8deff1f96abefa39146effa1bfa784a442df1d12d3e681991c1fb496",
        },
    ),
    "p840-9-m11": Dataset(
        name="p840-9-m11",
        url="https://www.itu.int/dms_pubrec/itu-r/rec/p/R-REC-P.840Part12-0-202308-I!!ZIP-E.zip",
        zip_sha256="cd7a415d0ab86b4e0cc35729f39a343f9f54f1d7cbe7e798a057cf06cc90fe6f",
        members={
            "L_01.TXT": "7d2956a090f70bf3ebcd7889f4f77d311f5da1608b9984d317599f048efd5746",
            "L_02.TXT": "17ade03ead19daed2e5fcb0694e15802426bab1b9afb812bf899d4a6929b8e43",
            "L_03.TXT": "a720d92166783421397d7048ca87e28f6f75ad3d69cc6e698019edfdde4d779f",
            "L_05.TXT": "1086001c1bf955c1279d1d87c96a2e2df798c02888d6d57a890fc2bd4e56a84b",
            "L_1.TXT": "b4306022d06403fee1f08fd0cb9949cc2cdcad8e13365a1162da5978f6bf6fe0",
            "L_10.TXT": "92eef1571f845171e850109c995016540ba30f005a5e461df5583dc4160384e4",
            "L_100.TXT": "a6e4c120f2deba88ede5a41779bb60085a4292df32f16ba80ce18eec1e6b3f40",
            "L_2.TXT": "4aac4c8e5fa8e04fba693c36a8a75bd4961190e331a0d164c62fb3947d1ed8a1",
            "L_20.TXT": "e8162b2a733a0834f49a3199a94a90e5b0be7397cdaa1824f154c4cc71996905",
            "L_3.TXT": "971d032440267e2ec34ffd414478a772103483777ab1d5ae085df987f39904c7",
            "L_30.TXT": "a0872890c24ae9a5193567e5a1a6cd509276615fd2aa59d4e0c7947a624edf16",
            "L_5.TXT": "36c64bb7b2b58618887d9732076f9c169cf9ddcc1b87dd10ee46280f624748d2",
            "L_50.TXT": "4d9772bdb7a10cdde47b511bf05082f54b685f69d33f9fe381db321f267ab1a6",
            "L_60.TXT": "cd07976ff929a81d05c09be1481e861859e508aefcc68a9f7b8b6dc1450ea236",
            "L_70.TXT": "06b1f1b68a84076fefea48fd49f2325144c0864646d90fb47a374cb6cf18fb1b",
            "L_80.TXT": "82a7626b6341c1e501fd47ac23d292c38e764317e079c5cfaf12b112d5ab8e8e",
            "L_90.TXT": "17ff1857b8cf0b5bc15525c126d8e667b7e3a7f0a7a00338d25c31d2ceb082b9",
            "L_95.TXT": "ad0cff3acfca86fa66019afd39a6c41b6b91c5440f611735b1a33680ab8c8698",
            "L_99.TXT": "fbc7056580f35ad97d8800cbc996f3d9ccd3b044ca55e9eaf499186be847151f",
            "L_mean.TXT": "8799c99f1d1235b89c1adceaf0750f48561a2dc2540e8534c82a9b712e5b93bd",
            "L_std.TXT": "c6d7ac05e732ded1a93541168e99478b782659a41c31bbd7052b11e9d61a2ce5",
        },
    ),
    "p840-9-m12": Dataset(
        name="p840-9-m12",
        url="https://www.itu.int/dms_pubrec/itu-r/rec/p/R-REC-P.840Part13-0-202308-I!!ZIP-E.zip",
        zip_sha256="fe91c0b0d9b58c9f892a1cf3139df7f772bc1a9870163ab78a154ed38108151b",
        members={
            "L_01.TXT": "9a3b2176dec1cd402753c172c1cbbf5ef23e55504a79e8d7f5a0cf30dfa4a35d",
            "L_02.TXT": "c9e9ba3b23271bbd624ee51e5aa2f449f42b69e44c8b7240f34d66e2a9d88afb",
            "L_03.TXT": "ba6e66baa5d69da4879ebe2ba845d282db7837fe05286c8824f0f6a7fb21cd33",
            "L_05.TXT": "c07acd5d2cae3fe00f7858e7367b77277bb46de078ecd484d22a5a22678f05b0",
            "L_1.TXT": "0f3cb774c434f215c107ed07d47326a5dea37e7f6bfb42ae13dedcd28fe63bae",
            "L_10.TXT": "7ccf4b50e69ca62bf9543c4ddfe7b69f2d403db4b28de8d541aed41f5973da6e",
            "L_100.TXT": "a6e4c120f2deba88ede5a41779bb60085a4292df32f16ba80ce18eec1e6b3f40",
            "L_2.TXT": "0ceb7519ee0e3bd95f88774c673d56c6d295865dae0baa5b4434bf7af0126a53",
            "L_20.TXT": "af6f52eea0adb419da9b92e37662c6fe48af3ff51c817f3d537f5312e57270d4",
            "L_3.TXT": "e6b001708bb72e319cbe30bcc520834aadaf51b9d0e822a7a54d58d627a4da45",
            "L_30.TXT": "3d4be139104b9294856366d293ce5d506ac475706d5e24e0e9d8ca2e948ad88e",
            "L_5.TXT": "973c853942b832ca1dd21b4a8377978712e63ae17de450d464cf8e3754477397",
            "L_50.TXT": "05697a7124bef379816ec78c6931ad2e0712c60695668f02c6b6645f8b2c731c",
            "L_60.TXT": "ad20aefe351a6d0efb5f6ec83e0a3a5fb3cdb236bb4d28eb655ebb8a8032af98",
            "L_70.TXT": "60c6409b3cc90adafd91ed967dbf9427952438cf674eb488739d50fe3dbde928",
            "L_80.TXT": "571d829f10917792d18bd7d9d386b03112b22c7ad40576d9878dd3fd83cec72d",
            "L_90.TXT": "42f9341abaecf6324195288d9a3df94160c5744977b4f10eec5eedf027d1189d",
            "L_95.TXT": "ef09ef71fbcf9a920011041bd899f97d6b54d6f2e9c3dac481e04f7d66785b30",
            "L_99.TXT": "95180c7b92d1da77faa5cdbe72d314a649221718f2bf6d04f6fda74782aadabf",
            "L_mean.TXT": "716e6b956df92604b24d91ce77b48688b5d8f0adc9322e38eb5a05aae835d639",
            "L_std.TXT": "d13bbf602d75e054989324e9db3880dfcd7945f467641ba6d4bf35039aaf7fd6",
        },
    ),
    "p840-9-logn": Dataset(
        name="p840-9-logn",
        url="https://www.itu.int/dms_pubrec/itu-r/rec/p/R-REC-P.840Part14-0-202308-I!!ZIP-E.zip",
        zip_sha256="c12ebe342a71d6da221ea2de4083cd59bbaeeaeda3fbbe5f974b2327c7bbadbb",
        members={
            "PL.TXT": "9aed64bdf13e3fa1d1b9384c5076c028b496c0ddffe7ebccc6e0b97fca0dac16",
            "mL.TXT": "2bee395e7a4908b5f7af2524683c262d4a45fd6047e3fed96357c50c1736ab09",
            "sL.TXT": "ea4b43b2b6adcc5c24dbbfef083cca3547d1e79c43b38db55193ba393a57d54e",
        },
    ),
}
DATASETS.update(_P840)

_TIMEOUT_S = 60
_CHUNK = 1 << 20


def cache_root() -> Path:
    env = os.environ.get("ACADEMIC_CORE_ITU_MAPS")
    return Path(env) if env else user_data_dir() / "itu_maps"


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(_CHUNK), b""):
            h.update(chunk)
    return h.hexdigest()


def _local_name(member: str) -> str:
    return member.replace("/", "__")


def _download(ds: Dataset, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=target.parent, suffix=".part")
    try:
        with os.fdopen(fd, "wb") as out, urllib.request.urlopen(ds.url, timeout=_TIMEOUT_S) as resp:
            shutil.copyfileobj(resp, out, _CHUNK)
        got = _sha256_file(Path(tmp))
        if got != ds.zip_sha256:
            raise ItuMapsError(f"{ds.name}: SHA-256 del ZIP descargado {got} ≠ {ds.zip_sha256}")
        os.replace(tmp, target)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def _split_member(member: str) -> list:
    """Ruta anidada → trozos: se corta solo tras un componente que termina en «.zip» (las carpetas
    dentro de un ZIP, como «Surface Water Vapor Density/», siguen en el mismo trozo)."""
    parts, current = [], []
    for comp in member.split("/"):
        current.append(comp)
        if comp.lower().endswith(".zip"):
            parts.append("/".join(current))
            current = []
    if current:
        parts.append("/".join(current))
    return parts


_NESTED: dict = {}          # (ZIP de origen, ruta de ZIP interior) → bytes; solo los cuatro más recientes
_NESTED_KEEP = 4


def _read_member(zf: zipfile.ZipFile, member: str, source: str = "") -> bytes:
    """Bytes de ``member``; los ZIP interiores leídos se guardan en memoria (los más recientes) para
    no releer un ZIP interior de 200 MB por cada fichero que se extrae de él."""
    parts = _split_member(member)
    current = zf
    for k, part in enumerate(parts):
        key = (source, tuple(parts[:k + 1]))
        if k < len(parts) - 1 and source and key in _NESTED:
            data = _NESTED.pop(key)
            _NESTED[key] = data                 # pasa a ser el más reciente
        else:
            try:
                data = current.read(part)
            except KeyError:
                raise ItuMapsError(f"falta {part!r} en el ZIP")
            if k < len(parts) - 1 and source:
                _NESTED[key] = data
                while len(_NESTED) > _NESTED_KEEP:
                    _NESTED.pop(next(iter(_NESTED)))
        if k < len(parts) - 1:
            current = zipfile.ZipFile(io.BytesIO(data))
    return data


def ensure_member(dataset: str, member: str, *, download: bool = True) -> Path:
    """Ruta local verificada de ``member`` del conjunto ``dataset``."""
    ds = DATASETS.get(dataset)
    if ds is None or member not in ds.members:
        raise ItuMapsError(f"conjunto o fichero desconocido: {dataset}/{member}")
    folder = cache_root() / ds.name
    path = folder / _local_name(member)
    want = ds.members[member]
    if path.exists():
        if _sha256_file(path) == want:
            return path
        path.unlink()                       # corrupto o cambiado: se rehace
    zpath = folder / "source.zip"
    if not (zpath.exists() and _sha256_file(zpath) == ds.zip_sha256):
        if not download:
            raise ItuMapsUnavailable(f"{ds.name}/{member} no está en la caché ({folder})")
        try:
            _download(ds, zpath)
        except OSError as exc:              # sin red, proxy, disco…
            raise ItuMapsUnavailable(f"{ds.name}: no se pudo descargar ({exc})") from exc
    with zipfile.ZipFile(zpath) as zf:
        data = _read_member(zf, member, f"{zpath}:{ds.zip_sha256}")
    if hashlib.sha256(data).hexdigest() != want:
        raise ItuMapsError(f"{ds.name}/{member}: SHA-256 extraído no coincide")
    folder.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=folder, suffix=".part")
    with os.fdopen(fd, "wb") as out:
        out.write(data)
    os.replace(tmp, path)
    if all((folder / _local_name(m)).exists() for m in ds.members):
        zpath.unlink()                      # todo extraído: el ZIP de origen sobra (se rehace si falta algo)
    return path


def read_member_text(dataset: str, member: str, *, download: bool = True) -> str:
    return ensure_member(dataset, member, download=download).read_text(encoding="ascii")


# --- Cargadores de cada Recomendación (devuelven rejillas del dominio) ---------------------

def load_p837(*, download: bool = True):
    """(doce mapas MT_ii, mapa R0,01) de P.837-7 como ``ItuGrid``."""
    from academic_core.domain.circuits.satcom.rain_rate import p837_mt_grid, p837_r001_grid
    base = "R-REC-P.837-7-Maps.zip/"
    mt = tuple(p837_mt_grid(read_member_text("p837-7", f"{base}P.837_MT_Maps.zip/MT_Month{m:02d}.TXT",
                                             download=download), m) for m in range(1, 13))
    r001 = p837_r001_grid(read_member_text("p837-7", f"{base}P.837_R001_Maps.zip/R001.TXT", download=download))
    return mt, r001


def load_p1510(*, download: bool = True):
    """(mapa anual, doce mensuales) de P.1510-1 como ``ItuGrid``."""
    from academic_core.domain.circuits.satcom.surface_temperature import p1510_grid
    annual = p1510_grid(read_member_text("p1510-1", "T_Annual.TXT", download=download), "P.1510 anual")
    monthly = tuple(p1510_grid(read_member_text("p1510-1", f"T_Month{m:02d}.TXT", download=download),
                               f"P.1510 mes {m}") for m in range(1, 13))
    return annual, monthly


def load_p1511(*, download: bool = True):
    """(mapa TOPO, mapa EGM2008) de P.1511-3 como ``ItuGrid``."""
    from academic_core.domain.circuits.satcom.topography import p1511_egm_grid, p1511_topo_grid
    topo = p1511_topo_grid(read_member_text("p1511-3", "R-REC-P1511-3-1.zip/TOPO.dat", download=download))
    egm = p1511_egm_grid(read_member_text("p1511-3", "R-REC-P1511-3-2.zip/EGM2008.txt", download=download))
    return topo, egm


class LazyGrids(Mapping):
    """{clave → ItuGrid} que lee y verifica cada mapa solo cuando se pide (P.840 tiene 23 mapas de 6 MB)."""

    def __init__(self, loaders: dict) -> None:
        self._loaders = dict(loaders)
        self._cache: dict = {}

    def __getitem__(self, key):
        if key not in self._cache:
            self._cache[key] = self._loaders[key]()
        return self._cache[key]

    def __contains__(self, key) -> bool:          # sin leer el mapa
        return key in self._loaders

    def __iter__(self):
        return iter(self._loaders)

    def __len__(self) -> int:
        return len(self._loaders)


def _p840_maps(dataset: str, probabilities: tuple, download: bool) -> dict:
    from decimal import Decimal

    from academic_core.domain.circuits.satcom.cloud_maps import p840_grid

    def loader(member: str):
        return lambda: p840_grid(read_member_text(dataset, member, download=download), f"{dataset}/{member}")

    ensure_member(dataset, "L_mean.TXT", download=download)     # sin caché ni descarga: falla aquí
    return {
        "L": LazyGrids({Decimal(p): loader(f"L_{suffix}.TXT") for p, suffix in probabilities}),
        "stats": LazyGrids({"mean": loader("L_mean.TXT"), "std": loader("L_std.TXT")}),
    }


def load_p840_annual(*, download: bool = True) -> dict:
    """P.840-9 anual: {"L": {p (Decimal) → ItuGrid}, "stats": {"mean", "std" → ItuGrid}}, leídos bajo demanda."""
    from academic_core.domain.circuits.satcom.cloud_maps import ANNUAL_PROBABILITIES
    return _p840_maps("p840-9-annual", ANNUAL_PROBABILITIES, download)


def load_p840_monthly(month: int, *, download: bool = True) -> dict:
    """P.840-9 del mes ``month`` (1-12): igual que el anual con las probabilidades mensuales."""
    from academic_core.domain.circuits.satcom.cloud_maps import MONTHLY_PROBABILITIES
    if not (isinstance(month, int) and 1 <= month <= 12):
        raise ItuMapsError("mes fuera de 1-12")
    return _p840_maps(f"p840-9-m{month:02d}", MONTHLY_PROBABILITIES, download)


def load_p840_lognormal(*, download: bool = True) -> LazyGrids:
    """P.840-9 log-normal anual: {"mL", "sL", "PL" → ItuGrid}, leídos bajo demanda."""
    from academic_core.domain.circuits.satcom.cloud_maps import p840_grid
    ds = "p840-9-logn"
    ensure_member(ds, "mL.TXT", download=download)

    def loader(member: str):
        return lambda: p840_grid(read_member_text(ds, member, download=download), f"{ds}/{member}")
    return LazyGrids({k: loader(f"{k}.TXT") for k in ("mL", "sL", "PL")})


def load_p453_annual(*, download: bool = True) -> LazyGrids:
    """P.453-14 N_wet anual: {p (Decimal, %) → ItuGrid}, leídos bajo demanda."""
    from decimal import Decimal

    from academic_core.domain.circuits.satcom.refractivity_maps import ANNUAL_PROBABILITIES, p453_grid
    ds = "p453-14"
    base = "P.453_NWET_Maps.zip/P.453_NWET_Maps_Annual.zip/"
    ensure_member(ds, f"{base}NWET_Annual_50.TXT", download=download)

    def loader(member: str):
        return lambda: p453_grid(read_member_text(ds, member, download=download), f"{ds}/{member}")
    return LazyGrids({Decimal(p): loader(f"{base}NWET_Annual_{s}.TXT") for p, s in ANNUAL_PROBABILITIES})


def load_p836_annual(*, download: bool = True) -> dict:
    """P.836-6 anual: {"rho", "v", "vsch" → {p (Decimal) → ItuGrid}, "topo05" → ItuGrid}, bajo demanda."""
    from decimal import Decimal

    from academic_core.domain.circuits.satcom.water_vapour import ANNUAL_PROBABILITIES, p836_grid, p836_topo_grid
    ds = "p836-6"
    base = "P_836_Maps_annual.zip/"
    folders = {"rho": ("Surface Water Vapor Density/RHO Annual Maps.zip", "RHO"),
               "v": ("Total Columnar Water Content/V Annual Maps.zip", "V"),
               "vsch": ("Total Columnar Water Content/VSCH Annual Maps.zip", "VSCH")}
    topo = p836_topo_grid(read_member_text(ds, "TOPO_0DOT5.txt", download=download))

    def loader(member: str):
        return lambda: p836_grid(read_member_text(ds, member, download=download), f"{ds}/{member}")
    maps = {key: LazyGrids({Decimal(p): loader(f"{base}{folder}/{prefix}_{s}_v4.txt") for p, s in ANNUAL_PROBABILITIES})
            for key, (folder, prefix) in folders.items()}
    maps["topo05"] = topo
    return maps


def load_p836_monthly(month: int, *, download: bool = True) -> dict:
    """P.836-6 del mes ``month`` (1-12): como ``load_p836_annual`` con las probabilidades mensuales."""
    from decimal import Decimal

    from academic_core.domain.circuits.satcom.water_vapour import MONTHLY_PROBABILITIES, p836_grid, p836_topo_grid
    if not (isinstance(month, int) and 1 <= month <= 12):
        raise ItuMapsError("mes fuera de 1-12")
    ds = "p836-6"
    base = "P_836_Maps_monthly.zip/"
    folders = {"rho": ("Surface Water Vapor Density/RHO Monthly Maps.zip", "RHO"),
               "v": ("Total Columnar Water Content/V Monthly Maps.zip", "V"),
               "vsch": ("Total Columnar Water Content/VSCH Monthly Maps.zip", "VSCH")}
    topo = p836_topo_grid(read_member_text(ds, "TOPO_0DOT5.txt", download=download))

    def loader(member: str):
        return lambda: p836_grid(read_member_text(ds, member, download=download), f"{ds}/{member}")
    maps = {key: LazyGrids({Decimal(p): loader(f"{base}{folder}/{prefix}_{month:02d}_{s}_v5.txt")
                            for p, s in MONTHLY_PROBABILITIES})
            for key, (folder, prefix) in folders.items()}
    maps["topo05"] = topo
    return maps

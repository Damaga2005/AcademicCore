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

# P.2145-0: anual (Part 01), Weibull (Part 14) y los meses de la hoja oficial (feb, may, ago, nov:
# Parts 03, 06, 09, 12). Los otros ocho meses no están registrados (sus huellas no se han verificado).
_P2145 = {
    "p2145-annual": Dataset(
        name="p2145-annual",
        url="https://www.itu.int/dms_pubrec/itu-r/rec/p/R-REC-P.2145Part01-0-202208-I!!ZIP-E.zip",
        zip_sha256="5791f77d397d165844ba04a3bd4651b7778b9c88620809123e3e694face306ef",
        members={
            "P_Annual.zip/PSCH.TXT": "987a2ad8aa6b2ea4933bcd93977223bdde2808ecc33b445ab584c780d89eebfe",
            "P_Annual.zip/P_001.TXT": "130b770c6e18c00f5684146adcf2efed19aaa93ad149bc48f9cfcc6ecb170006",
            "P_Annual.zip/P_002.TXT": "b702e21a84a5cc72652daf39fef8e053e127673ecb45f9b5dfca6d2997274498",
            "P_Annual.zip/P_003.TXT": "54fbf64c6a1b7f73c54d818e58254e0ca30b253e3a9f4b8c86a108a5a869e00e",
            "P_Annual.zip/P_005.TXT": "14200b16c5b09d32cc376e2ccd6d086b82c464f21cf8974927bb8cba12267efd",
            "P_Annual.zip/P_01.TXT": "b9f91a6c4772925ea2ccadc0d792a85bcc05444051f078a25c37af75132b64f6",
            "P_Annual.zip/P_02.TXT": "a4c3545bc3be559cf451440b0b8aa8ec72013b17e85c230015fd00489388eb08",
            "P_Annual.zip/P_03.TXT": "a13ecd5ddd4bb96d31ba373c1e51cfa0c37e35c3433610bbb2d201a0526f446b",
            "P_Annual.zip/P_05.TXT": "096792fbcafd24cf5d6f09e54f7c95019d479d46875c97a69b4c15a9de16d839",
            "P_Annual.zip/P_1.TXT": "7c7652c5e099bcd2573ff8e4235cad2ac7e0bfc134fb44393991626b165288eb",
            "P_Annual.zip/P_10.TXT": "84f84ae4cb7c39c99800ef8db8d5ba13fe9b99a3ae47ee51ff8c41784d613f2e",
            "P_Annual.zip/P_2.TXT": "002b39c9d703e390aae674d43af442baadea77e8bf26314373b9349ee630a33e",
            "P_Annual.zip/P_20.TXT": "0975fda569f8d73cce8204f4dffaff9c43027fc30db04f6941372d1695814b3b",
            "P_Annual.zip/P_3.TXT": "62b08c4274a4cbbae5dcfe0bd1a552fad495497f66290d72a4adf21683b2b35c",
            "P_Annual.zip/P_30.TXT": "d06b8a816b27c330783ead8f79d7db08a99d7bd141fdb2d29ff238ab3b747d0f",
            "P_Annual.zip/P_5.TXT": "eda623e6e95b43e5443980ac9927cbbdd94850e78a6c29462b61cf27122889f1",
            "P_Annual.zip/P_50.TXT": "9958a657d447cf725be055b66271b7f1b02c7b82aa42270e381cb1e4511e8f50",
            "P_Annual.zip/P_60.TXT": "dd4229e68e678ac18599e8d4822496cff2e8c8262843a07c5c511a22dda1a80f",
            "P_Annual.zip/P_70.TXT": "d2b5a675671b15db39cf4cf1c3ca07e4eb478e9be68507541aeb4f68f894cf45",
            "P_Annual.zip/P_80.TXT": "9d7b7f75175939641f3e8d4413d52b70276d5f8ba0a9a243a0b9db22c9be3c18",
            "P_Annual.zip/P_90.TXT": "ee4b82246180fcd3f56228e45c724d058bd00f3e438019ac86e9142474430d1d",
            "P_Annual.zip/P_95.TXT": "06c34731ac12c06e620bb9406900c76795a9758e69651eb5fee5721f3108349d",
            "P_Annual.zip/P_99.TXT": "543c1aeb063daf37b9090846f7b57158600ef7f7046ab8f997f8cba4f62915cf",
            "P_Annual.zip/P_mean.TXT": "2c380269c902cc5af35046117cfc99cded6197884d615560036ce75c98e904cb",
            "P_Annual.zip/P_std.TXT": "5ff069b31d05af2b99035092619d7ab0fe78cee26fec04abd2fa4ede01bdcb46",
            "P_Annual.zip/Z_ground.TXT": "26b1a93d76b228ba86389a8db83662b80b3cdd08d8f5160d5a85b65c659bada6",
            "RHO_Annual.zip/RHO_001.TXT": "02b7d4c703d9dd71f28db961d3527f4b1d69ef41fef38299d690a3ff76802491",
            "RHO_Annual.zip/RHO_002.TXT": "daede56b2360ae42e202b3d75db1bb6ca39fee45d3161ab2c561430ac5a16b57",
            "RHO_Annual.zip/RHO_003.TXT": "0b530f80e92972e1c7a160b52654b7d2d7b9af0c7571c2dff7e2a343ad827e9f",
            "RHO_Annual.zip/RHO_005.TXT": "0064d53f1d455049694774c8f72bf24b11f8fc92ec97ab472b83387f569d73a9",
            "RHO_Annual.zip/RHO_01.TXT": "4fe620a594e4e41bdc32a8a42eeb72539435d6d77ab243496e1de3afc59d63ea",
            "RHO_Annual.zip/RHO_02.TXT": "9ec66b23853f195e1b93848acd0030565cadf989eb064bf6215dd39898f5be42",
            "RHO_Annual.zip/RHO_03.TXT": "1eed263699f31bc9294b0bb732cad205b4677870df5ba734b330c96198c84e2c",
            "RHO_Annual.zip/RHO_05.TXT": "7b4b605381d1960a0cc6ff7133b20f159aa05e07adddf3e013f2a999f78a53a5",
            "RHO_Annual.zip/RHO_1.TXT": "403e523e282badcd71d01a130b72ac253ca43d44801a543cdd53f9975a9c8f9b",
            "RHO_Annual.zip/RHO_10.TXT": "3fb355c968ab48eedc929434013958aae168aa15bac795c88efa800f359cdc1f",
            "RHO_Annual.zip/RHO_2.TXT": "6dad844de60c0a308c7d56a9f46486e55322a08e5e4cd6dba2c1d35b0c804799",
            "RHO_Annual.zip/RHO_20.TXT": "096bea5bb1994735f3f11998fdd651050ef9f21338e1c9d3291d1ad42ae48d57",
            "RHO_Annual.zip/RHO_3.TXT": "5c1fdb87f974a2e243355c93168dbab0d7f039576991609f77a69af7ed6342b2",
            "RHO_Annual.zip/RHO_30.TXT": "ae069479a91902c869666761ff919e29647fac71d21ad56ca8ca5b1b793065c9",
            "RHO_Annual.zip/RHO_5.TXT": "91c1bb9165210323f9caebeb0cef0b3232549627469d497adad3c1ade4628f1f",
            "RHO_Annual.zip/RHO_50.TXT": "e624b3f9cb2c76b28d18baa770641abe1e67074d545ef46e1675741cd1bb8245",
            "RHO_Annual.zip/RHO_60.TXT": "45b88a2e650e5813cd8943ee339ddc54927725730bcf04e3c6d9499d54aabcbb",
            "RHO_Annual.zip/RHO_70.TXT": "766910fde805fbc20df9e701f0a501ec10f88f03cca6a757837f50ab0b3440a1",
            "RHO_Annual.zip/RHO_80.TXT": "311f1617bd134abb45a0a91cad53e1f233aba49173a237bda12786728e923afb",
            "RHO_Annual.zip/RHO_90.TXT": "11d6e9f951a44a26d0854780b9c5e50ed72237b6193af5a87ecdad8b9a4505a7",
            "RHO_Annual.zip/RHO_95.TXT": "bfd397253db32af3fcc2648e4d9c409e33c7fcaf0cd4952759418366adf34877",
            "RHO_Annual.zip/RHO_99.TXT": "9dea726386789f11ba69d928a2e89e5e5b6cdc1a746427229884b8af5e70765c",
            "RHO_Annual.zip/RHO_mean.TXT": "092a2b25723ae143679ce3c938fd3c587cf3d524f26bfac9bf7699d52d39c1bb",
            "RHO_Annual.zip/RHO_std.TXT": "df4b3adc8606c473153680b4b587cab2a74a67e1b189f2893a120f2d686434d0",
            "RHO_Annual.zip/VSCH.TXT": "eb541b121e29b30913baaae4b6efc9099846d66f9e30ce3579265c77c49a0559",
            "RHO_Annual.zip/Z_ground.TXT": "26b1a93d76b228ba86389a8db83662b80b3cdd08d8f5160d5a85b65c659bada6",
            "T_Annual.zip/TSCH.TXT": "a26de04989a93bbae9aaaa5b52a62f1f13510d4b7131103d3ea429699dc54b66",
            "T_Annual.zip/T_001.TXT": "57d7f9e18ce8f9a53dad912cad8bd3f6b0114a03b15523ab432fc0f75e7dd19b",
            "T_Annual.zip/T_002.TXT": "f8d1965d6a4577a62c98cc8238fa259f9d6f45dce886c91db5cb43fcb63dcd39",
            "T_Annual.zip/T_003.TXT": "c756c45a5c3ac6d9fa753ba4e25adc940e4e909f4bd99c2715cea0d27d94ca29",
            "T_Annual.zip/T_005.TXT": "ba72ec8b4b16fbbe699dbcdaa03c7be81420ef667f5da3a494ff729e610cb8a0",
            "T_Annual.zip/T_01.TXT": "5bda8e98545ca4c30d6cf557f277593bafc4408251097d1e936d641507004089",
            "T_Annual.zip/T_02.TXT": "406cbc7f1bf44945aaf2b0f2082c543ecb9493316e0203b17e864c825938c9a5",
            "T_Annual.zip/T_03.TXT": "baa1ef54bca9b258ec3825e956d816f43e89300947e26c3d0261b6a16e7bc4ff",
            "T_Annual.zip/T_05.TXT": "74fffd3abbed15aba9806ee0f2cd784cfefd4bdb73a695b365e5834c00532a97",
            "T_Annual.zip/T_1.TXT": "3e3f203e6fab4364fbd2ecad05ed2cba4f9d6679b175d5d634ca8c7e9e4bd717",
            "T_Annual.zip/T_10.TXT": "4be8a712dadee5dad455225d59295acdcd847f045e063ca84cc47aff7d290a4b",
            "T_Annual.zip/T_2.TXT": "0b6e029794f65091bc5db4c400b4db7a10a66bd0b68ca7b96891f18eede16d86",
            "T_Annual.zip/T_20.TXT": "b1ea21bb71dbe06ee6419464251dd67dbc6eebf81dbe6cd1117f58ff733cba5e",
            "T_Annual.zip/T_3.TXT": "34ed134e011b279c4f5b757bcbff60b42c2ab10bfd69d1863c08e1167694e1a4",
            "T_Annual.zip/T_30.TXT": "139e8293858bb98e3fbff96bf13888ac8f1fa2c7812d77b98dd08b2e42113b4a",
            "T_Annual.zip/T_5.TXT": "24670b03b2bf6df59b53652f4a647be7b16366a4c823ce4092778e227f760a83",
            "T_Annual.zip/T_50.TXT": "682738db59d43d1a036ae3956df90f790be543651f1f92375ec9bec8c77ce7b2",
            "T_Annual.zip/T_60.TXT": "0b5134d930cf58ccbbe73b89021533250e0106b9ff1f55110fb484330af390a5",
            "T_Annual.zip/T_70.TXT": "f7d829fdb0046a4baba1adebc8055fc2964bb7cd977fb42406aec415b706de64",
            "T_Annual.zip/T_80.TXT": "79b6988ff62acb2beee694641a1bef27146f9d87d86322e48410b92dfd499ad8",
            "T_Annual.zip/T_90.TXT": "ff0c2d8fcf8c09c8fd397c32ed0c2a61d1e812b590709a996463059f6359cc6a",
            "T_Annual.zip/T_95.TXT": "ab5dd2b4e016d58eacc4c0c7d5d3c449ffbf0cd2e67c6c0b4995ccfc4f5c08b5",
            "T_Annual.zip/T_99.TXT": "9a2d0ac3cab318f633ee6f269dc10fdbb8d9f4379842652f86dbd63ce18ae9db",
            "T_Annual.zip/T_mean.TXT": "5659aceac006be140e64671eab52446cb186e92e4a1f10cf7adcea6f5d30823f",
            "T_Annual.zip/T_std.TXT": "84900538ba4aca8e078150fb3153ebfb6dcdb75ad6ad33da4e721e031b0386e3",
            "T_Annual.zip/Z_ground.TXT": "26b1a93d76b228ba86389a8db83662b80b3cdd08d8f5160d5a85b65c659bada6",
            "V_Annual.zip/VSCH.TXT": "eb541b121e29b30913baaae4b6efc9099846d66f9e30ce3579265c77c49a0559",
            "V_Annual.zip/V_001.TXT": "d99ecdc4e56eda3da60078a796e3846a718a4b333bc8242ddbbbe98a5f41425b",
            "V_Annual.zip/V_002.TXT": "25c232ca43995e6865dac9631661fb69e7b4b92fd8125b560ea0bf8b89f01b3b",
            "V_Annual.zip/V_003.TXT": "4f8f28675eb5727fb6cddc6b4ab91a1407bc9ef18809fc379b2242f3d242f44f",
            "V_Annual.zip/V_005.TXT": "36e3222348d403ecc62364e4a07ac41bfe0604ef8f746831dacf70f69a3cf9ee",
            "V_Annual.zip/V_01.TXT": "62d5c1cc579e0739174b6cdef0c8fda930c32f4468da1c393c77fb7a532fe958",
            "V_Annual.zip/V_02.TXT": "326a2b55e25ad7ba88e366e12b3506b7828e0915cefbb0a6394b58affe1490e1",
            "V_Annual.zip/V_03.TXT": "26cd0fde07457914b8e3af7841561955843cf3ff080432ec01f0538067d171c7",
            "V_Annual.zip/V_05.TXT": "3e15a5c30afed6f9cdf466e1870b0bfe8db9c4068cb26f3c23ba4fd27338e211",
            "V_Annual.zip/V_1.TXT": "f537e265a1f9e3cc2275b4545049bf43c81b2a338f64e96e62d4491f43edf469",
            "V_Annual.zip/V_10.TXT": "a70cb6c471c7003f23df1af0663ae1251ad6d1c6b824596e48783d672451bd8e",
            "V_Annual.zip/V_2.TXT": "f6b4336c896ea6e25cd0866aad47e3c7e5b8c362abd47b4bc117a5594bf2dbd3",
            "V_Annual.zip/V_20.TXT": "0205a09949068b45dee6379f34bb57d43501faefaa9e5482c7fce1a1f0ac513d",
            "V_Annual.zip/V_3.TXT": "dcfb6f5bfb5f33a1d3475dfe0c5f811c5774dd87930d8649cf7c7ead6f764eaa",
            "V_Annual.zip/V_30.TXT": "ad6a2581d238aa25d777b0a108c9f11c264100093d6cb92d39200918ac78260f",
            "V_Annual.zip/V_5.TXT": "303d9a10881fa44962fddb5eaa8891ec0dc2231feb4fcb444872acb3d6d86e1a",
            "V_Annual.zip/V_50.TXT": "a0b6fec136b217d0e5d9b4b2004eeba2724f0e4cee21f8c113a00dd121f7f473",
            "V_Annual.zip/V_60.TXT": "b917b4597b67c9172a444d14eab17236a9dd861511a3b8ca9b7c5bb2d27f1bed",
            "V_Annual.zip/V_70.TXT": "d89cc25bad6a85aadaa5505666b6fccd51847a56c16bc4854968459aace07a72",
            "V_Annual.zip/V_80.TXT": "6b17ec11deb9111d32bf31e99ae8f299924ec9ebdeac34769330cd44c5fe4a02",
            "V_Annual.zip/V_90.TXT": "24e70ffaf1f031c41882440374d7f6b1085054d9901f5efa7580b7ddeba44f33",
            "V_Annual.zip/V_95.TXT": "39f15876f0b6994d3550550f6e749758f9dfdaba9f67d0c70df44d3a49e61da7",
            "V_Annual.zip/V_99.TXT": "edc750ec82de2e7aa83eac432b09ab72d74de642b7a11a6241902971e763ba94",
            "V_Annual.zip/V_mean.TXT": "238fc232c9820c79f62d265c03c8c0e98bbae51f0bf41a58df9b966a8b329f5f",
            "V_Annual.zip/V_std.TXT": "1e0e9e6bcb37c36fe9bffa37824a37dc923c26b235a5b9b3bd596363c5981c32",
            "V_Annual.zip/Z_ground.TXT": "26b1a93d76b228ba86389a8db83662b80b3cdd08d8f5160d5a85b65c659bada6",
        },
    ),
    "p2145-weibull": Dataset(
        name="p2145-weibull",
        url="https://www.itu.int/dms_pubrec/itu-r/rec/p/R-REC-P.2145Part14-0-202208-I!!ZIP-E.zip",
        zip_sha256="6872eb68b8f018b21164888714d1d2dd33606bcd0e7ef0f4d927eb7829915713",
        members={
            "Weibull_Annual.zip/VSCH.TXT": "eb541b121e29b30913baaae4b6efc9099846d66f9e30ce3579265c77c49a0559",
            "Weibull_Annual.zip/Z_ground.TXT": "26b1a93d76b228ba86389a8db83662b80b3cdd08d8f5160d5a85b65c659bada6",
            "Weibull_Annual.zip/kV.TXT": "6c87ca116b79f8d22f9960fd4a817585ff927ccaaaacbe7584bd8fff25a04c79",
            "Weibull_Annual.zip/lambdaV.TXT": "d4924aa5060c9b7813d3b9f45b2e1105c93b76fbd552faaa0ef610f939025edb",
        },
    ),
    "p2145-m02": Dataset(
        name="p2145-m02",
        url="https://www.itu.int/dms_pubrec/itu-r/rec/p/R-REC-P.2145Part03-0-202208-I!!ZIP-E.zip",
        zip_sha256="4a9c0fd69d76ea1576147e6bbbc2966164ab3007493512d6424586d5bdaf7730",
        members={
            "P_Month02.zip/PSCH.TXT": "40b8f148f63f1c5a03e10492e41aa479f0af0fc2ff01592e87b38ac46f69841b",
            "P_Month02.zip/P_01.TXT": "aafec7fedebadc46043869dcc4ffd64f8e64b0fdf61d6c105ec9dd5bdfd4753a",
            "P_Month02.zip/P_02.TXT": "7a71b886db30c0b30a9f63c28b023a529acf60a4c29fc0948fe772fbbdea506a",
            "P_Month02.zip/P_03.TXT": "b3dff43a6f9a2ce628b2fc912df6914fb7b121909ef9d63c31f37814d6e90977",
            "P_Month02.zip/P_05.TXT": "c5d48c4724c19ac1b9cbd19b0e753c69431caa2616f45ba526dd5e6fff0d1328",
            "P_Month02.zip/P_1.TXT": "8191b12815fa0e43c9ab107da6d38d2cf0178515a5ea89e6b039ca42891fa2f2",
            "P_Month02.zip/P_10.TXT": "b5aca35c3419525bc643473c27dcd6bbe2a9000cab8b955ccedcae97a800f0f2",
            "P_Month02.zip/P_2.TXT": "bd1387ee0e519235752cebc40c5745fd333dc0ae2bee489b91d4a6ae7d8a44c5",
            "P_Month02.zip/P_20.TXT": "6d3cea591d85901f0cb7c731837e9bcd46ff79b342fd030c412b8f8727c30c57",
            "P_Month02.zip/P_3.TXT": "beb897c3c5d42554fef2cc185320f0f96de25d20af061a81d471ec69ff20245e",
            "P_Month02.zip/P_30.TXT": "7dada73847f500acf9bfcbe5f21be32dc026b766086934903967db2e2b0d4a94",
            "P_Month02.zip/P_5.TXT": "e5df5c06376fd975b05d5f2c2ff114737de14f3c2ba7fb1f5a68a27f52158cd6",
            "P_Month02.zip/P_50.TXT": "8a3ea7ff4b12893281d817bcd5af5460ad647969b8411467568c42ff19b8c914",
            "P_Month02.zip/P_60.TXT": "18dc6c36f54d34afeab4e6744d92f9ff9df46af5c9d5dac896137d1468de8636",
            "P_Month02.zip/P_70.TXT": "3481b877ba55796d5bda553b9397b4bb39dd8c393a1accc3288f22d89c09e1fc",
            "P_Month02.zip/P_80.TXT": "6c95c2ec1211684564d85515fd15edc7dcce7bcaa172f453f4da9173f0db8afc",
            "P_Month02.zip/P_90.TXT": "21a12ca656c452f0aaefdc971c47b0b2a092902fd2a60435c260512ca19d289a",
            "P_Month02.zip/P_95.TXT": "556723d0db8c7ad7dd2eb5139917bb2fe78b97cccef637b790eac6f68cb4ee4f",
            "P_Month02.zip/P_99.TXT": "e2289e439db47474f9e980f99cf76e1dabde51f830222eac72c5271008671d4d",
            "P_Month02.zip/P_mean.TXT": "9c99225e7b0fe37cde80067de848c9fef0692c9d932e814d24f4dcfcbd21d091",
            "P_Month02.zip/P_std.TXT": "1b50a391df58678e36d35d3775173691cf3ce35628f333f8ebaac248481e35bb",
            "P_Month02.zip/Z_ground.TXT": "26b1a93d76b228ba86389a8db83662b80b3cdd08d8f5160d5a85b65c659bada6",
            "RHO_Month02.zip/RHO_01.TXT": "2695faaf3467059e4e8a39841961f92206f3128829042fd69f95d3411cc96214",
            "RHO_Month02.zip/RHO_02.TXT": "17e4e7f72e727d59b407da37d650ace50cb44482fdd7ba7a381d228b17387cb4",
            "RHO_Month02.zip/RHO_03.TXT": "0f4293888fe56c6453222f03787015c3e4591ebd3c72035d7433a300d0449bbf",
            "RHO_Month02.zip/RHO_05.TXT": "6437f5de8ecc0ac4a9b171238d4801a6dfb3e7053cbe712a5c8e75d367639717",
            "RHO_Month02.zip/RHO_1.TXT": "7fc397012146280abe3828d0b6a4034602c50ae4de83f495f10522790d679abb",
            "RHO_Month02.zip/RHO_10.TXT": "99b39bc1771daf1eea4b2198f6a74823fbf5e4a68eb6f12c93009bd9e9f4d823",
            "RHO_Month02.zip/RHO_2.TXT": "6e6900bf52bc9a3e75e51de667c78502fb2f4dcee536845c7a58d6dea37e0f4c",
            "RHO_Month02.zip/RHO_20.TXT": "4a906bee4c5bc77b7611f80c65f7b129422b084a6cb52959eb0fe9f004a5e177",
            "RHO_Month02.zip/RHO_3.TXT": "8ca9ad8e2b0c4a35ccf572aee965ca9f0eaf88f740a7813dc7c955170032b08b",
            "RHO_Month02.zip/RHO_30.TXT": "e46db6ba96c9d9b5d2fe0e1ce6869b31da45bccc118a59f821f4df144efa4996",
            "RHO_Month02.zip/RHO_5.TXT": "2a39d0cff1fac2f9f3eda34d30f564db8acdd61eb5bb0438cf4c9705b04d2af8",
            "RHO_Month02.zip/RHO_50.TXT": "aacff9f51b91c30ea1125d41b856ccd6f9cb46688ea09bba351f71932e498c11",
            "RHO_Month02.zip/RHO_60.TXT": "e635bb8928bd0b1fa650e642244e35bbc0e0e057fb2ec6050a2f0bd783e2f531",
            "RHO_Month02.zip/RHO_70.TXT": "621218f069898d21a457b0aa9018d7e5ad27e8e9c83fa343ac941ad01cb892c3",
            "RHO_Month02.zip/RHO_80.TXT": "a9151f1e6a4f8407d3926b40c5e2bf3a8fbeee26f889ef81bfb6766b82c23916",
            "RHO_Month02.zip/RHO_90.TXT": "7d13834890af4b918bdaea8da4f0f49b2144c5a5107dfe1db9e5205a2f9b33aa",
            "RHO_Month02.zip/RHO_95.TXT": "5ad0b6db42c86831f0f583ea8d5705567ac7c77076a3dc71a9bcbc7318a38c37",
            "RHO_Month02.zip/RHO_99.TXT": "a800166cf1519cd79ee9f25f17e2867952d7c9a475b18c166a6c3888fa047e45",
            "RHO_Month02.zip/RHO_mean.TXT": "7416c1c4e53cd4138b548ed1d5f8b073ea9cc8ffeafc3abcb3fc1015a4ce62f7",
            "RHO_Month02.zip/RHO_std.TXT": "303b0aaedd6675e4d2885c80b0be35beed846ebdb745c42417fa470c8a20c66a",
            "RHO_Month02.zip/VSCH.TXT": "c6b846378037c7effa8dfca214b61f51cf693a3cc3a0bfeb9196eef68b939efb",
            "RHO_Month02.zip/Z_ground.TXT": "26b1a93d76b228ba86389a8db83662b80b3cdd08d8f5160d5a85b65c659bada6",
            "T_Month02.zip/TSCH.TXT": "96efb0f02a067738c521673721dd022c3be5909a067c78fdde4e7aad687cad4e",
            "T_Month02.zip/T_01.TXT": "adf56621c92e588897ae2a4ac0a885fc9deea13ca0fa7a50a784f2501f583d6b",
            "T_Month02.zip/T_02.TXT": "0f757f6a7832843c3440616f4d5372d15c46e89e611b803a9c158092ecd5ff1b",
            "T_Month02.zip/T_03.TXT": "6315f7e1327de5386310e4a0a8181473b4c62b3230a023ec77f576c3c92ab07f",
            "T_Month02.zip/T_05.TXT": "a4f5dc61b60128587c90e03545e34c45f29212e55d187e84db8f8cf8349782a0",
            "T_Month02.zip/T_1.TXT": "c3122366f78e50b6822c922ffbb073bd7659e6c93c7a26ec7976fa1793b7e0fc",
            "T_Month02.zip/T_10.TXT": "fb1df66e6e3262474523bfaa5a50233af094002e52bdf65b6b7c20de5d35a62d",
            "T_Month02.zip/T_2.TXT": "694f86a47d1e40e451156183f2ffa7457ee303f72cfbc9fcfcf5bb3a0830d7dd",
            "T_Month02.zip/T_20.TXT": "38ee431956671176439e1a9fabc50252aaa7123527e8611b6d79b21966160e54",
            "T_Month02.zip/T_3.TXT": "b3a2c75770a549c0758008d7430f63358f7504227c647a0691b62eceae05f27f",
            "T_Month02.zip/T_30.TXT": "4b8f8e4ca463e44c711d6a071848192eca0f136c4ef992b4ccc4c5465c020055",
            "T_Month02.zip/T_5.TXT": "9c6f7854bbd8c14b204fdb21a3ebedf7eef9e9a3097ec42b52a8510397b66e79",
            "T_Month02.zip/T_50.TXT": "aaa227bdc28328b692c7ca5fb47dfb89299aa0fdefdbbef9818810434e1686c1",
            "T_Month02.zip/T_60.TXT": "19f56fa2e6cedd5b4795778b172124570f25e1f097a415c7cbd3a3cdb9c8cf2e",
            "T_Month02.zip/T_70.TXT": "b4e1ad0718e89182a1d2e7fc115cd212fe9d214fb23d417f4eb4eb62550bfeaa",
            "T_Month02.zip/T_80.TXT": "eec1dd09779b3a4cdf3820f0dc84a7c394b42007d4a2836e97c938f2923394b5",
            "T_Month02.zip/T_90.TXT": "6ec5da4ba25b69615cae62965d24b750fa601c4a8e0566dc6521dba12c2c45f2",
            "T_Month02.zip/T_95.TXT": "c7c8d3b139523ab2e634c6795565fec682b51b54da40a67acd97a3eebddc3903",
            "T_Month02.zip/T_99.TXT": "0a2451fd55ea407835830c6c0ad2cd2ce3caef4f8a6e1ac5218be294119dfbe9",
            "T_Month02.zip/T_mean.TXT": "a2b823c096f58c488450a98a4e851989987e328a03c009cf0a67c35c7055b63d",
            "T_Month02.zip/T_std.TXT": "baafbade58ecbd1f79c7e410135f60a6de162adc8a03330e69d0291b6c9acf6f",
            "T_Month02.zip/Z_ground.TXT": "26b1a93d76b228ba86389a8db83662b80b3cdd08d8f5160d5a85b65c659bada6",
            "V_Month02.zip/VSCH.TXT": "c6b846378037c7effa8dfca214b61f51cf693a3cc3a0bfeb9196eef68b939efb",
            "V_Month02.zip/V_01.TXT": "8e431820e35f0cbf657aaf3b63dd5ee9b43b2f455900f428e7e87c4b5701178b",
            "V_Month02.zip/V_02.TXT": "32f860d069a4296649abf212a7c6aa3c1225a9f80f6f07f2be50a92b345bf06b",
            "V_Month02.zip/V_03.TXT": "1085058922d835971b68a6bfcd78779c1086f0bf3184cd1591def99849e253a8",
            "V_Month02.zip/V_05.TXT": "1b1219492b3912bfdc504422c40d0c8513377b3965088daeb07d8827381b3c3b",
            "V_Month02.zip/V_1.TXT": "5988cf8391ad20939bf5ac0d79058d7f36e8a3cc169261a0b94d1593033629a8",
            "V_Month02.zip/V_10.TXT": "11ea24e1e26d960f7e6cd483e6ffff4a10d67eda8453aa7fccfc60492bec38a5",
            "V_Month02.zip/V_2.TXT": "91d4ccfa9f2bf68c7d43e8ccfa626dd2af5f4e0ec85405464a349ffc3081bc85",
            "V_Month02.zip/V_20.TXT": "13593f2f273d3c551f91ff4f3fc706fe91195b9de9ec5ea8e79e12c9e25e0225",
            "V_Month02.zip/V_3.TXT": "c827776a4fdd9c4012fae53da2f33627b25898c80033ffcb40db71cace394351",
            "V_Month02.zip/V_30.TXT": "a8de0bd943ea03a2578cfc8a661cff499cb04886dcfc6513d95992f65dc50706",
            "V_Month02.zip/V_5.TXT": "65eb0b729c70451374482487515dadaa4eb782af96410ba0f56a8bda71fb4d2a",
            "V_Month02.zip/V_50.TXT": "652e4bbd6e0d2ee97350b0b06ea0a004fc25fad0569e4c8dea45626208f65a5a",
            "V_Month02.zip/V_60.TXT": "9d66a4aa9e78144ef9607d1e3dd9d766823936e66df050cf58b506a91584c02d",
            "V_Month02.zip/V_70.TXT": "7ccac353db0f40475f064fb40ae6f41c6b59a6a4174ee10de93b60171a70ca0c",
            "V_Month02.zip/V_80.TXT": "e2f2fd10b173a74aca2d7f145ea824125966b7c133bbc10028cd5f75988282b2",
            "V_Month02.zip/V_90.TXT": "d1d3d8101230182b40388d4eb2297309f4aab3e7d12617b38a875acc56ef281e",
            "V_Month02.zip/V_95.TXT": "be607ed0d241455e4948929299ca072a088d836f1847c9efaea302e82c546f85",
            "V_Month02.zip/V_99.TXT": "1ffdc1ed10c2993111b75d1e7d372d2f24ad7e8f41b2dce9272c126f0248dade",
            "V_Month02.zip/V_mean.TXT": "f7ffd35b3cfc6edc1d8b1b108a463bcc1e5fa7bb273523163330458b522e6d69",
            "V_Month02.zip/V_std.TXT": "d95208babd666586c8299779f7965a9a72d4d6b31f161e81f97e8aa1960de67e",
            "V_Month02.zip/Z_ground.TXT": "26b1a93d76b228ba86389a8db83662b80b3cdd08d8f5160d5a85b65c659bada6",
        },
    ),
    "p2145-m05": Dataset(
        name="p2145-m05",
        url="https://www.itu.int/dms_pubrec/itu-r/rec/p/R-REC-P.2145Part06-0-202208-I!!ZIP-E.zip",
        zip_sha256="52ded978ec328ad21970c095fd5a5517e95ab001dc68d6bffe538d482679cccd",
        members={
            "P_Month05.zip/PSCH.TXT": "34d9dcbcc164e9159f65220b9ca7a664098a27baae29ab77ed68ce8c466629cd",
            "P_Month05.zip/P_01.TXT": "9b4e3391482e80437fa70af1a6d1a5e4a3c22b2978edfb81949146805ef8b187",
            "P_Month05.zip/P_02.TXT": "f5649fbbf650b2aa45cd869b735b1961367941f86e524063ea9881fd66173931",
            "P_Month05.zip/P_03.TXT": "3d78c1a471b4cbbc57986dc7b9c3ea24272224b59852c125d34b31727f4cc520",
            "P_Month05.zip/P_05.TXT": "0b03fdea06734d681eee91719c626f8dca8a2d5dabb5ad69c9961310235be4bc",
            "P_Month05.zip/P_1.TXT": "3fa9f42ac1981603c51d202477e6381097caf28a8a2ba0958988d10ea77d1c9d",
            "P_Month05.zip/P_10.TXT": "36d83d8118b60c73ea28015d7b6f92f6cc7da7e6c83b9fabe33f652d658126ca",
            "P_Month05.zip/P_2.TXT": "7745678d5950def52ecccdc76b261a0ba7288ff7ad25d6b61958eeab49dfcb75",
            "P_Month05.zip/P_20.TXT": "3cd82f11071410ee6ecf85fd564186d30f19582eaacf0dd77926c68ba24c945e",
            "P_Month05.zip/P_3.TXT": "1c2a9a6888c95c4a84740628cdc62097fcd21631574ae414443442daf4f2cb53",
            "P_Month05.zip/P_30.TXT": "22e586b407c90958ef374d234d4ee3a5b8952bfe9a88bba7a42f4258e0e4b9bf",
            "P_Month05.zip/P_5.TXT": "49377759ac8d6ce47679880e4baf152a359be9738a4d16aa67bff34950e05142",
            "P_Month05.zip/P_50.TXT": "c0e8653aca4a25f29decba97445bcf2b4c92c8647c19cf3e997085f65ac77e49",
            "P_Month05.zip/P_60.TXT": "b8c15c53a5eed6cd782b01b17e44db18a81cbed6ec963c1ea8ca5e9c563439b6",
            "P_Month05.zip/P_70.TXT": "424f05cfada12229ba425ea23229bd1fe4d86e6a5572c3d279634245e15d5280",
            "P_Month05.zip/P_80.TXT": "36f5ef7331cf4fe8cee48c177c969d288cdb803647ff0e0951a3e02bf8ee9a86",
            "P_Month05.zip/P_90.TXT": "6329cfc46e16e6b8423a0f88e4ee862f3080ebe4823a1d3b5b9ab80c75166a8e",
            "P_Month05.zip/P_95.TXT": "1051b3a2f5bdf0558a9f9a2498223ea8bca32953bf4263962909f12ccdc5fd39",
            "P_Month05.zip/P_99.TXT": "0d981823e42fe793d3ddd06afedace9549b3bda03a1450f4f962ffdfd7654951",
            "P_Month05.zip/P_mean.TXT": "00a360459be667a8e9217b92a7dfb702e70663cda2b50be043060d947fadd625",
            "P_Month05.zip/P_std.TXT": "8cfa2f748f9d75abb4c683b6c718e67824f0d284dc970d0d91bf975575be058c",
            "P_Month05.zip/Z_ground.TXT": "26b1a93d76b228ba86389a8db83662b80b3cdd08d8f5160d5a85b65c659bada6",
            "RHO_Month05.zip/RHO_01.TXT": "13ab20761c6dee02282f2a274be41cad1ef1b14e19201ef439dc400d0c5914a6",
            "RHO_Month05.zip/RHO_02.TXT": "77893436077fb2ff28d4a2f3f61d9b509f5c979e88e17b9c21c191b7d508ac62",
            "RHO_Month05.zip/RHO_03.TXT": "ff629fd335af4165e4dd5c691035c1033087e8bc5837ff69573222acaff13733",
            "RHO_Month05.zip/RHO_05.TXT": "d6df841046228e8c103a72aabce0d99d36484748f952be3301ac658db4c2a068",
            "RHO_Month05.zip/RHO_1.TXT": "5455cb26d7632a3df031c7e26e987ef9b36d646bb7ff885ed7bd12b30e4f3b06",
            "RHO_Month05.zip/RHO_10.TXT": "1a21d26a6f71c7a1aa18c3195a163559e037453b331bbe4e9c92190df2cca79c",
            "RHO_Month05.zip/RHO_2.TXT": "0056a4e34d4f30bc3bb49075723a4119bff932a7379051746879883e9e2829f1",
            "RHO_Month05.zip/RHO_20.TXT": "d21857265b5aa46f9122de45481beb65f24de50cec447ff16e4fc4e7b3756b77",
            "RHO_Month05.zip/RHO_3.TXT": "e1084a5b1c32e2de5fbf685bb84568fe96a6843142cd1bdb2c1ac62903e9d8df",
            "RHO_Month05.zip/RHO_30.TXT": "c06701591170723675e42fd2f056915a7093039156e00ebedb85a9f8b30c7a2b",
            "RHO_Month05.zip/RHO_5.TXT": "454ae011db22cd2c78d28b1ed230dce6538a4accb8f24f358497c8ee98189ca7",
            "RHO_Month05.zip/RHO_50.TXT": "3dce334750fc17a92207f1cc1b0277667f21dc189d4d9c863a6d103a99dd2a95",
            "RHO_Month05.zip/RHO_60.TXT": "abe4a6507495072b400beb19a0aba5fd30d3611de0d6e1f62216f4d773ee69d1",
            "RHO_Month05.zip/RHO_70.TXT": "86dc69c3ea00944a028cc3bd1702114728a760b9f623981c95ae10c333d2bfac",
            "RHO_Month05.zip/RHO_80.TXT": "2eee0bb28bcb495a6f3d9ae5c59238e1ee047521a0f06f62647f9c41e43ddb26",
            "RHO_Month05.zip/RHO_90.TXT": "d3eef4e3b7e17474d49fe22d03da6ee86a5bc239fe93cf3ed3e61877cfd4b9a1",
            "RHO_Month05.zip/RHO_95.TXT": "af407a8d228fc2c0d8e26ef57e5f846dfc92b0f9c2d2ff70be896eb5cb801c94",
            "RHO_Month05.zip/RHO_99.TXT": "0d12ad599703a61055990392912939af896d6c9e3ef813a5c931e55bfd01c28e",
            "RHO_Month05.zip/RHO_mean.TXT": "fdd321ca71be70e148c98f0b745cb47cf8ba42ee73509c4da6bedcec98feaeb4",
            "RHO_Month05.zip/RHO_std.TXT": "31567d8e96acdc68925e7603fae9fd69d4570957e8ec0bd43eb731bc50d40396",
            "RHO_Month05.zip/VSCH.TXT": "3d58d705e9a364f805801ab902855455811f37588b7f660ab22d97b1fb2735d4",
            "RHO_Month05.zip/Z_ground.TXT": "26b1a93d76b228ba86389a8db83662b80b3cdd08d8f5160d5a85b65c659bada6",
            "T_Month05.zip/TSCH.TXT": "a55f213b23c36b5a80d2a57fa68a9de3cfbc593e9b303c91ba535a29ed594514",
            "T_Month05.zip/T_01.TXT": "05730d8c99362d67429ce8cff107d842a2154192414008b4b765b4db03624609",
            "T_Month05.zip/T_02.TXT": "51d85b7426b7a4cff56d0be86ea7f68fa8ada6559ed4777b598bc1a773e23e3b",
            "T_Month05.zip/T_03.TXT": "06254240a5cb5b8ace94f874a73815d3f981eafb10108dd44244d2dd1a249f66",
            "T_Month05.zip/T_05.TXT": "8bc4e362b50337935c76fd411ac2f25af0ef464b068642c763a2e7fe43886984",
            "T_Month05.zip/T_1.TXT": "fb650a2fab0ed8364a4a07bc01d7c6c107d897ffe1fc4df7001869c10d75f1f8",
            "T_Month05.zip/T_10.TXT": "c8db697fa5c5e1f1a2911ee8d3977c2bc870eb557b3ddeb2af9f4265b4d5989c",
            "T_Month05.zip/T_2.TXT": "7d195730ac6ec53f21b708ad237aa17ee0ddfd060690ec55070ff52876dd1925",
            "T_Month05.zip/T_20.TXT": "8fb5bafb69eec7ee46d8160e765aa080691f9cb8078559c81389d006f281d0bc",
            "T_Month05.zip/T_3.TXT": "6b5fe8de5ffdd3d758e03fd9ad8954a58eced8a58b38ba2703ec9d7cfb81eabb",
            "T_Month05.zip/T_30.TXT": "5ad51bf04bc6a9f47be1ca74b6116592edf040bae7035327875cc211dd55e8f5",
            "T_Month05.zip/T_5.TXT": "5d5a5aaaa2854a607e040801effb3fce753d938e8cba8730cfb4e67efce5615c",
            "T_Month05.zip/T_50.TXT": "f2dc2ad774dfb000033448a2e3fcb135a87b2097a31d16fce76c1118bfff581f",
            "T_Month05.zip/T_60.TXT": "a072ca2745a6b4660cede1df9671b02f64fd5eb73b4450dc332947b2d7b168a2",
            "T_Month05.zip/T_70.TXT": "2fa0da3ff09053b36c45827916a31bd9e894c19242dcc9c2af7b0cf03ec29a6d",
            "T_Month05.zip/T_80.TXT": "9468f8778d11ba12a8a1e7b5c2b8b927ba1ed6ced128f4847b799425844e2bb6",
            "T_Month05.zip/T_90.TXT": "24073df4283391350fbaa0642fc0c5e3b0c1b89ea78d33e8b0c9913abece9562",
            "T_Month05.zip/T_95.TXT": "1cb6e71e4a206ad7d2c58f7d3ca9cb1313f8f191309d62c592c693f8e0e8b815",
            "T_Month05.zip/T_99.TXT": "e5a5630b21c4881c63dc93409a5df6e0813bb88d367117320abf94c315ca3a2b",
            "T_Month05.zip/T_mean.TXT": "8c600c09cc7a0987b18d00405dffd96ddbe4bd65247217f02cb2a6e1efb4445a",
            "T_Month05.zip/T_std.TXT": "f8770015e087e541939d97c8d8c4ed8b377c2ffb3e6c0fac39d61edb11b1ed93",
            "T_Month05.zip/Z_ground.TXT": "26b1a93d76b228ba86389a8db83662b80b3cdd08d8f5160d5a85b65c659bada6",
            "V_Month05.zip/VSCH.TXT": "3d58d705e9a364f805801ab902855455811f37588b7f660ab22d97b1fb2735d4",
            "V_Month05.zip/V_01.TXT": "ae7831d5e639f5150a697125ac6737a54263ffce4f6416a75a20a7b5a10a7743",
            "V_Month05.zip/V_02.TXT": "39c552f48c7c7f1bba769ecc056e58234d23f7762dbe7ec56e749efe3732b19e",
            "V_Month05.zip/V_03.TXT": "8258ea9248ca06073f2dbda73fe5db3d7f99216c7908fc26fd40f180599a1b94",
            "V_Month05.zip/V_05.TXT": "b2e04eefbcb23facff2c20ba21c9e4cc5bdf30215f48527ae6611a1992a70128",
            "V_Month05.zip/V_1.TXT": "cace083dd83d27f2c0bc88d8ad66e2826e5aa9fff38a48b14a90908a1e4acd6c",
            "V_Month05.zip/V_10.TXT": "a482866a6f73a377e9ee70132defe542517a4a6468b399e887dfb161e812afb3",
            "V_Month05.zip/V_2.TXT": "1168fd915dfb9c4191e3bc738d3bd5e31fc38af404fea4e4547e9ef5f2d40b13",
            "V_Month05.zip/V_20.TXT": "809dd7d065a247be68ceb422629b063d4eb3de5b02027858100b19168b41f2fb",
            "V_Month05.zip/V_3.TXT": "891fa7e1c9dfeb2259cb6629bad96f3e27e2dba156848d16958f1e451ca95152",
            "V_Month05.zip/V_30.TXT": "7bbb6d3825210b24380091253b45d3eaefd865474f964568a9eecfc55152d580",
            "V_Month05.zip/V_5.TXT": "ce090fa842b35737dabf8d48cbf7753d27d95b30987e81490efc1f6924dc0e58",
            "V_Month05.zip/V_50.TXT": "b9ecb3342ddfe6597df676ba7b08b04b163080f6a4d37117dbb09d4dddd8c879",
            "V_Month05.zip/V_60.TXT": "5241df3b0083eb3dad88cf8041dc61455c8065a59787d7e6e403f5dcee7faa27",
            "V_Month05.zip/V_70.TXT": "ef436b9f5cd2a83b1bd30d8c5ceccef2f7c2c050b7ad03b2b73331e6135e3001",
            "V_Month05.zip/V_80.TXT": "093933dc115eb3204ab0d1f796052bf6f9fc4531d40dbe22c98d2376272b57bd",
            "V_Month05.zip/V_90.TXT": "b072cc3b00c3725a262eb56bd3c960adde2b96e413e0d16070ccb6b6291a38a6",
            "V_Month05.zip/V_95.TXT": "cfacf847f92f7db815867c7ebca4168a45b4e9eaec951eed2f70a99fc00c1fbc",
            "V_Month05.zip/V_99.TXT": "912f599958e66228e34625d239239a5632f93186caf862e18c19e3b046393e74",
            "V_Month05.zip/V_mean.TXT": "f3c9daa3f38881a17147352fa16ce9123d097f658d1708bb13a3e4506266e343",
            "V_Month05.zip/V_std.TXT": "1890d640a75b26bbefb0f4803ea13405fa7281376af59136ac06e8cdd4baa615",
            "V_Month05.zip/Z_ground.TXT": "26b1a93d76b228ba86389a8db83662b80b3cdd08d8f5160d5a85b65c659bada6",
        },
    ),
    "p2145-m08": Dataset(
        name="p2145-m08",
        url="https://www.itu.int/dms_pubrec/itu-r/rec/p/R-REC-P.2145Part09-0-202208-I!!ZIP-E.zip",
        zip_sha256="e2a8e20990a166b6eb7770181d813dd5f70022e325ae4f2033c97298c8ec6403",
        members={
            "P_Month08.zip/PSCH.TXT": "0cfb78079346f06df46c495ae1e2a930c5752ed036ceabaf1c9761eafedc2543",
            "P_Month08.zip/P_01.TXT": "729d28cd5578e2b2ed2ea09f1031dc981dd69dc87893e01f99346e2ec62cf5b9",
            "P_Month08.zip/P_02.TXT": "0ef0c2a2616a870316cddcc2a4d06227eca4f253210493bafa73fed03bbac05f",
            "P_Month08.zip/P_03.TXT": "93c3c887539c0477a3f839cccb83481c5662fc51ba1de006833cfce7769dd6c4",
            "P_Month08.zip/P_05.TXT": "0e72336c4c3a9582dc0b3aa8e9ad958b653bd0fba3924e97004793af0c2067cc",
            "P_Month08.zip/P_1.TXT": "0e1e6797902cddba889a13f285e5d501e11d61c43b976e8648522c1e6efe2732",
            "P_Month08.zip/P_10.TXT": "c3e83ec6d1784eb7e934755ac3bcb184671d326e8da21d61a69e27fc15f75cdf",
            "P_Month08.zip/P_2.TXT": "25ec073ee4e0235a8575cb5a80c86eb6659faa0bd6fb90b0cf5b3b7f41c503b8",
            "P_Month08.zip/P_20.TXT": "d8791f7f48302eb036a571f39719f9332296f9cff583edc7553fa503f7696981",
            "P_Month08.zip/P_3.TXT": "977190268027d04ae9202247602f49c4cbea401a3c559706d3a0a69568dda378",
            "P_Month08.zip/P_30.TXT": "c41f3f7f29e81a7038bbb29867f8cdfd321c032bced95dface566a5aedf33ede",
            "P_Month08.zip/P_5.TXT": "944221727a5e0a4fb3415926fec3f1649e56612ce013ec29892590ba25ea5a4c",
            "P_Month08.zip/P_50.TXT": "506f4bbf2b732fbb1b655fa5b14623d77d65460eec42fb7bad5ce1b923584fa1",
            "P_Month08.zip/P_60.TXT": "af3e54e1101ca4f8c8d81e8cd9c907d5fe4c588f48edd97955869efe9a26167b",
            "P_Month08.zip/P_70.TXT": "8b2a19fd39203a7bae49ed6338a8a651f743e7e479ecbcf9c19cd591d227428b",
            "P_Month08.zip/P_80.TXT": "00d1276c93ed6f02ed6c4526d2a369c9ea4aad77b04b861a367f49279bc9a8b3",
            "P_Month08.zip/P_90.TXT": "5d2e99de6f0026a26f06547dde74a0086836a56711c570d0ca7e2b75e6a07d5f",
            "P_Month08.zip/P_95.TXT": "2f91bfc1184592654d170141ab1acb4cebb4fd79e11f87ea17a347dd8ce6fdc8",
            "P_Month08.zip/P_99.TXT": "e09fc1e7ea3ed47fca8756391973e1ac50a1c4f5a2c68b7a61884ce60e3e4dd9",
            "P_Month08.zip/P_mean.TXT": "902c3df88c104deacf9a8411046c6fa5abd4c29eb281e6dbbbc70bbe251f4381",
            "P_Month08.zip/P_std.TXT": "196296f573d490d96ba7d2a8c8eed4fb855ca136d44a0fe0b34c53d90ea127c2",
            "P_Month08.zip/Z_ground.TXT": "26b1a93d76b228ba86389a8db83662b80b3cdd08d8f5160d5a85b65c659bada6",
            "RHO_Month08.zip/RHO_01.TXT": "ba8f5a5c108736b3b400660eb3aed65678969b14c5a641e70ea258cb1b79789d",
            "RHO_Month08.zip/RHO_02.TXT": "38bdb257eea1645170b0e592d0e4d8dda18cf05570a974b0017469430e5b058a",
            "RHO_Month08.zip/RHO_03.TXT": "3dc9134d55b306f6b6eff6a251be6045ed1f1ff910c83f049c8944ec62364fb2",
            "RHO_Month08.zip/RHO_05.TXT": "d6d5e413a47d104cf2f145e20f4dbc84338406dac4fe478242afb978edd24858",
            "RHO_Month08.zip/RHO_1.TXT": "f3a878584d0a352dd850b8edc95457fdd236a4518c3230d4508ec49e5ed791cd",
            "RHO_Month08.zip/RHO_10.TXT": "ca2c2f0ac0730a8a8606a6018416326db71d27971d50d85ee3da9124cade8190",
            "RHO_Month08.zip/RHO_2.TXT": "e2f2845172c8558579506231f9c2b06b4853e43e4dc6c798500842e497d1b6cc",
            "RHO_Month08.zip/RHO_20.TXT": "12f6bd18888a99905e7d40ec093deaafded3727714090cbb7fa64dd3b6b00c11",
            "RHO_Month08.zip/RHO_3.TXT": "153f77ced6b6d8ef973cc3b4af942299554ee01685dfb83610b7ca1bd78c70ce",
            "RHO_Month08.zip/RHO_30.TXT": "872afc307092705df53955dddd0a606fb6e98cb1d3ddffb3723ba3548d4eb5d1",
            "RHO_Month08.zip/RHO_5.TXT": "155edd77ee6302ab73f87e989777c4b8d5d96acb848cf7903ffc36095ce65803",
            "RHO_Month08.zip/RHO_50.TXT": "e55d3a81ca9889920efc246c3dff03c44f780754ce66dfbbba5b5e491f3a8cb1",
            "RHO_Month08.zip/RHO_60.TXT": "158e85128a84b06f6011c066620a7bb24cbfc3f7c0b165f1f5b006301962dd22",
            "RHO_Month08.zip/RHO_70.TXT": "29ae3e35587258c4d5cdf5ac3b1aa7b30fd4ffe74d443b4d3eb73c39ab03f77b",
            "RHO_Month08.zip/RHO_80.TXT": "413c8414a32b264b680f388d40cdc8e7ab3cacb2f210b22a58b9905827a408df",
            "RHO_Month08.zip/RHO_90.TXT": "b5bab27c0efc2466b8e2a4123f9ab202296a863f33833f45eaa8eeb1945f94ca",
            "RHO_Month08.zip/RHO_95.TXT": "54c492a896a1b17cedbafbe0e657c91f5fb8c1c8f41df1027e453d7ebfa3525b",
            "RHO_Month08.zip/RHO_99.TXT": "e998a33532a07d5ed76def67eb78ab01e12fee4ef45c92f87fe9b9a7645b3369",
            "RHO_Month08.zip/RHO_mean.TXT": "ff137f427b14128d1c77865a7cdef0b1e1e57e650b3f4b4252183a308e5b5a62",
            "RHO_Month08.zip/RHO_std.TXT": "2fcd21239a50d163b36527e3fc3027ee82d15b59a7bb4e3f3011daa7b7ec1cb0",
            "RHO_Month08.zip/VSCH.TXT": "b24a3aee604e7ab869c486edf6569fad408f22d16748983c6a3590f13146e0ff",
            "RHO_Month08.zip/Z_ground.TXT": "26b1a93d76b228ba86389a8db83662b80b3cdd08d8f5160d5a85b65c659bada6",
            "T_Month08.zip/TSCH.TXT": "1636263ef441ec97026e646f9466d6b3ea78d545216e430ed1c04e8bc6bbb3f1",
            "T_Month08.zip/T_01.TXT": "b210dbfaabb3ef7ad7de5643780e8ea390763783fe139d642a263e525d702d89",
            "T_Month08.zip/T_02.TXT": "62602a05ff97eff843752a0871d90c44f5093e1cef5341ed3a9cb8ca90e43aeb",
            "T_Month08.zip/T_03.TXT": "9064e320e5bacf52340928a67529708d2ce8dc4b0765c4b5230a3bd20a4348cf",
            "T_Month08.zip/T_05.TXT": "e9c2b024c0bbb7e681cf46971aafb46143420f8c7f68bfb31cfa863e050775d7",
            "T_Month08.zip/T_1.TXT": "107faa71ad1e873de0f8f5262edbd1ac17c37323684aefb46b41bac1a5e6441b",
            "T_Month08.zip/T_10.TXT": "b956683e48d95875921af6b2cbab01ae8f1c9dbcdbd983463daead08f85861d6",
            "T_Month08.zip/T_2.TXT": "5c795cffac689c8655831c801afe7b38000d9ca00549f4530fe089f654b2ed42",
            "T_Month08.zip/T_20.TXT": "93edd96c423c419afca7afd9d0f1f05fc2389071280810524ea3e7b0eff1c7ec",
            "T_Month08.zip/T_3.TXT": "92a06862ace6333ca77897220b5f2baceafc4cd64e3c381ffbc690e392bbeef4",
            "T_Month08.zip/T_30.TXT": "fd19c57f043e0f8981591177460271a831ed92cfe5d2e25d89f67a3c7485f614",
            "T_Month08.zip/T_5.TXT": "dc90a6d86b38d5657fbf7157cebc957c2297e2a4b3d4a3869ce79ad1ee1edbb0",
            "T_Month08.zip/T_50.TXT": "b5b3ccc502862364f24433f9693217789e748103f2e6451c0fb245d70c39b131",
            "T_Month08.zip/T_60.TXT": "057c7a9afcd6df610ebd95b2e499f400e0de9484c76eac8117c474922a24c777",
            "T_Month08.zip/T_70.TXT": "05da7efabc922ad5ca89eb53a567dbe6aea9c70ccd6b0d657e4a023c1a77fc49",
            "T_Month08.zip/T_80.TXT": "09389e9eb6709f35e21688f8b603ddf763fec990b2c2821abd4275ff8ad3677b",
            "T_Month08.zip/T_90.TXT": "35ac340dcb714b36f267a9d6e7aa57ad826b577dc2a530fc3d57e49ed0a0ea30",
            "T_Month08.zip/T_95.TXT": "776e12045cfe33caca185ce863197988477082544ce063daf8a110446785ba63",
            "T_Month08.zip/T_99.TXT": "4da2382fd5a78de4decee7b55bc5b171b783adae67a793535b7cbe952b8a737a",
            "T_Month08.zip/T_mean.TXT": "fb79efead7659796df2cd5ca8e44f4da52a17acad03b70587a56c4a922d2b089",
            "T_Month08.zip/T_std.TXT": "12dff87a58b08ac8c4e51680f2677e4f57e167829ba99e8727db0f864656defc",
            "T_Month08.zip/Z_ground.TXT": "26b1a93d76b228ba86389a8db83662b80b3cdd08d8f5160d5a85b65c659bada6",
            "V_Month08.zip/VSCH.TXT": "b24a3aee604e7ab869c486edf6569fad408f22d16748983c6a3590f13146e0ff",
            "V_Month08.zip/V_01.TXT": "923bdec1f7d6f411d408b401d153e7363f4f28c4f872f8d9a05cab1ccc9c5497",
            "V_Month08.zip/V_02.TXT": "bf13787e472ec4ea3f593cf4c25244d02ab25675cb2288de78344a1ce1821a0b",
            "V_Month08.zip/V_03.TXT": "33110eb22c1a1d7db11efe9776e38913223a2d0f75a880f75af45d3aaa8ac304",
            "V_Month08.zip/V_05.TXT": "b4ce52a0b3b82204ad8b49f5478cda3b1d63671d884b7d4c3cea1ff43fb62777",
            "V_Month08.zip/V_1.TXT": "c08a28d9cb3d9822443bddc3cf3d91dee167dcf56489b90149dceba7e74d1a09",
            "V_Month08.zip/V_10.TXT": "1e82806128d17ccd9623a640ffc8dc1945f77721b35cbdfb289474868e0d4f3a",
            "V_Month08.zip/V_2.TXT": "04e75f68f92f4e27ef55c98388e34f0cd0c412ed75c558b83b3a66a42c114134",
            "V_Month08.zip/V_20.TXT": "716ffe97553e519109cfe50ea8f23a3d340046b252c46f4663921baef077b399",
            "V_Month08.zip/V_3.TXT": "17fd204cc9096cc866fc94ad1bba6ab02720128305e2e5821b143ea737ebc5ab",
            "V_Month08.zip/V_30.TXT": "a9323bcd622f8ce7d1ee2c88a863c19fa19cce034c8c534d42591f4d1ca86c4f",
            "V_Month08.zip/V_5.TXT": "bf2640979757a516d3dbc9b33cde07e7ee4da79387f5538707cb5ccb77ec85f3",
            "V_Month08.zip/V_50.TXT": "4062dc94c4970c7750e6773a629ccbcee2a00c0083a602939501ce1e47ee706d",
            "V_Month08.zip/V_60.TXT": "c2490fcf6cb40703dd28b4dcb5f3ee57ca0d87b57cfc57207f56cdad56dbdbfc",
            "V_Month08.zip/V_70.TXT": "32a9a1ed6b551c9680b0af5e5a7fa144b487b4492a99fbb51991f807f63186e7",
            "V_Month08.zip/V_80.TXT": "0d81099194fbd664251204cd97a3a7250e91d31bdbb2a1565993f0620206bd44",
            "V_Month08.zip/V_90.TXT": "3729e1da0e89c3bc920bef38074ef874908750146beef5a01bf48cdbcd5a6659",
            "V_Month08.zip/V_95.TXT": "ee5f5008e5ce2289731e5346d3cf65876ca8bb209891aff82bf407d19b35a534",
            "V_Month08.zip/V_99.TXT": "bef0003989e870ee6b1a9bab98ba0e4defd8d6b222e2ca55d70aabac1305ac3a",
            "V_Month08.zip/V_mean.TXT": "ed9c88db9f71508f2e7b1489f96926dd01017661b4917aecaac6cc324de74c73",
            "V_Month08.zip/V_std.TXT": "a6ed22a35aa579aef6671a7ddac944a3081330d6b655d11d872cb6031b9390c6",
            "V_Month08.zip/Z_ground.TXT": "26b1a93d76b228ba86389a8db83662b80b3cdd08d8f5160d5a85b65c659bada6",
        },
    ),
    "p2145-m11": Dataset(
        name="p2145-m11",
        url="https://www.itu.int/dms_pubrec/itu-r/rec/p/R-REC-P.2145Part12-0-202208-I!!ZIP-E.zip",
        zip_sha256="61cd334ec2a0e1173e94f855733ef19c030b84387b9c81a6f90c55ae3053ca23",
        members={
            "P_Month11.zip/PSCH.TXT": "6c3a11e1874977528133450669510d6b00280d5e2ea4581c4150dd502c553ba5",
            "P_Month11.zip/P_01.TXT": "cb25ae10aca15a48a6e72513e4ac2f8f461fe32cad59e3e1e12275299df57039",
            "P_Month11.zip/P_02.TXT": "3c90bc4fdd1723182fa53063b1890019c16314c3cf85d6f861619beda848dfcd",
            "P_Month11.zip/P_03.TXT": "e00325e58086256b38e925b03e6f46decce93da914aa25a24eac5f84f9af6277",
            "P_Month11.zip/P_05.TXT": "2ac42c8df854796a5ae79254577c9fbc3b5a79d4eaed9e074d8f6434e00e9c92",
            "P_Month11.zip/P_1.TXT": "5d34a5756ae240f413a925d0b2ccc4acb11f21912bb06010da3ce6d4fc43d0f7",
            "P_Month11.zip/P_10.TXT": "5d6cdb6aa496a76ed39e2dd6ed9d7df3ab4c2df881254d606bc89a5b00bfcd3f",
            "P_Month11.zip/P_2.TXT": "e830ff5178aa795bd08d6c3dbc0787ddb245f264630cbd10866005c19af4502c",
            "P_Month11.zip/P_20.TXT": "e4fd8ff5c0e3165401ddba6a5b8fa1fd0e180f19a2b176df9df4235c73e94260",
            "P_Month11.zip/P_3.TXT": "9c7dc4c6b30469c954ffc3389ef036fdb4c78916c96022b615ee4c3b227a87f5",
            "P_Month11.zip/P_30.TXT": "8ddaa6602ea77d47ca3cecf3d8d189de6392c9d0e2510dd15c78e77c3aa4fb34",
            "P_Month11.zip/P_5.TXT": "b8adf59bd66f8741394eb722386c26bc017d2564915e8d6f10cf297adc8abaa3",
            "P_Month11.zip/P_50.TXT": "b77a8218f69940d785339f598ca5f315cbf72829319d5ab991d02e222d71f877",
            "P_Month11.zip/P_60.TXT": "a7b0212e9f61893d5c90e95a9aaf5b0a03fa7f9803d8377a6150bed9a9a25acc",
            "P_Month11.zip/P_70.TXT": "b9439df95b8a9479487017801230f683421c689e4e9691dcea2e083bc9638677",
            "P_Month11.zip/P_80.TXT": "73c4121c1c8ecba362a663a7e50b6b76894cf3f312b356dd886d2d722143cec9",
            "P_Month11.zip/P_90.TXT": "961d74ec2548d2ff7c8da24ccdbf7b58aa08321943fb739370c0097ff6dcaf30",
            "P_Month11.zip/P_95.TXT": "4ef24d1a475a62ff2034f5db8393506f229bca790a26f88e57196f7b88701db1",
            "P_Month11.zip/P_99.TXT": "c967b3bbaa49136eed925a9c49c2f0779e9c014a2b0c4cade5e355bd33f19d23",
            "P_Month11.zip/P_mean.TXT": "21975446eae50a13dc3ae4cbb6125b82e7f3bd9116307b4c31e7c8dc4750cd3f",
            "P_Month11.zip/P_std.TXT": "70930679a96784776f5d634e6e12722ae1f0fad14cb7397b62619693df860496",
            "P_Month11.zip/Z_ground.TXT": "26b1a93d76b228ba86389a8db83662b80b3cdd08d8f5160d5a85b65c659bada6",
            "RHO_Month11.zip/RHO_01.TXT": "7eb266ad19e63098ea57f599257d1f9d9b27b21de0b6c965c35c03312382984b",
            "RHO_Month11.zip/RHO_02.TXT": "49830027975b2db3ffcf63838da0daa86f3f1cc8a495c0bb96829e5bce3965a3",
            "RHO_Month11.zip/RHO_03.TXT": "05740fa5d044fd92af7ae6ca7d39aeaef13d3cb3c5ca6d1fd254658e7da59dc5",
            "RHO_Month11.zip/RHO_05.TXT": "084a37b099ebfbea3ede125638723c535fe7c185bb4e66dd288732b331ee77bc",
            "RHO_Month11.zip/RHO_1.TXT": "1e40bcdc86e0c2db867f9362b93b5729368eb7d231581c3731b392a0e7032a48",
            "RHO_Month11.zip/RHO_10.TXT": "d3e0f0a587cf81a4c3ec3839e538843073bee8994b9a186f96e2b0be342ce661",
            "RHO_Month11.zip/RHO_2.TXT": "24578f24524940d430f2c28ba36e7bc580df7836e15478bcdfe8e8fac63e6dd8",
            "RHO_Month11.zip/RHO_20.TXT": "505a290c0ad4730c2569f15a409eee25aa35ba1be59e3fcbfaf31580a4b5074d",
            "RHO_Month11.zip/RHO_3.TXT": "1115c02c640d4c912486e287c2c49df74030a410f99c91bd4bfe41b555ae375e",
            "RHO_Month11.zip/RHO_30.TXT": "75f39d4d5519a304a32365228eee5a961b04bf4d49316f28d020050b99f48fc1",
            "RHO_Month11.zip/RHO_5.TXT": "6c26cc0dc6a146306bdee07f05a4f215ea1fb29b436877233e6c77565650259a",
            "RHO_Month11.zip/RHO_50.TXT": "668df3fa02780236890e479ccd4cf7ef78aa2b02dded7488a5765d9e16c6c7ba",
            "RHO_Month11.zip/RHO_60.TXT": "93af84871e9557a4ca58d8920d8f8392a7ac3343b437c404906dd6f9735cab69",
            "RHO_Month11.zip/RHO_70.TXT": "179ce01b55c8b4f6b184e51de99613b8a0cc79769f440649e76da5a84fcaf8f3",
            "RHO_Month11.zip/RHO_80.TXT": "849d233d4a8990252e135754217b92a0ab5fe3d0565de64b2dd14599a8827480",
            "RHO_Month11.zip/RHO_90.TXT": "a23280cd68cc5f6c33d8c61572b9ef26ccc9a7f22db1f215cdbc0583980a746a",
            "RHO_Month11.zip/RHO_95.TXT": "a48418929fc6bec19d66835dc96419a347526c217751c5f6c07123fedff72928",
            "RHO_Month11.zip/RHO_99.TXT": "5c8426d128740c36961299c8694b86c388e6ca20949c3b47430103a0abe5e0cf",
            "RHO_Month11.zip/RHO_mean.TXT": "d0d655931a8576cfb88dd4f2183a9ab2ab75f46ac53383741e43feee30505da8",
            "RHO_Month11.zip/RHO_std.TXT": "899060062c36fe148c8761f0a2d8f8d5611400c14752427dd265a9bd76c2b453",
            "RHO_Month11.zip/VSCH.TXT": "3d7ad468710dc94e6337a2bda16dd40f63b1b8039729cb8e3447daaa8a7e2b6c",
            "RHO_Month11.zip/Z_ground.TXT": "26b1a93d76b228ba86389a8db83662b80b3cdd08d8f5160d5a85b65c659bada6",
            "T_Month11.zip/TSCH.TXT": "d9c3ba410350584dd007e37753f9cfc494c1372f7c97525b76a1acf8dfe27543",
            "T_Month11.zip/T_01.TXT": "5b79abe9869532ca7181a7b5f664f6494535a1dca25155bc6327139b8e49a64d",
            "T_Month11.zip/T_02.TXT": "fe0b93863d642092124d0b08e131dcfd509c5c02f8eddf3f89eca6100714c814",
            "T_Month11.zip/T_03.TXT": "b5708ba4c75da029513737aef774ab935451240789aa40263701308a4429c5d7",
            "T_Month11.zip/T_05.TXT": "ca7f7fdef56d503ee28bda9d796b5320f2aeba0fd81998490c5eeb9838572dcb",
            "T_Month11.zip/T_1.TXT": "87ec8f1a613932f289ba1ef94284ed015650622fbca8441be24fda2818f63029",
            "T_Month11.zip/T_10.TXT": "943dee96b56bee7663e2cac562b854e1cdfa2f7ff75096430da9a66af82a08cf",
            "T_Month11.zip/T_2.TXT": "4f9f1480d5fbc6c397a142ceaa62ea1354715151ab739e8364558c2a20f59c06",
            "T_Month11.zip/T_20.TXT": "c39715fcc4ed8fa4c64f1b55a556dee89518b83377e655d6ec14e9ae0a1ca847",
            "T_Month11.zip/T_3.TXT": "49df42787b8037609fb3088e849ced4255d32e7614e68e78ee760b036b025141",
            "T_Month11.zip/T_30.TXT": "ae7effaa1ec4b95be7776376951f2dd817a5216b05df61b09a51bf85af687856",
            "T_Month11.zip/T_5.TXT": "539fab8479d86fbf12e8c1a4e8d9e0458e09434ca5bf32fd5e6b94ab94422fe7",
            "T_Month11.zip/T_50.TXT": "ae7de7860206ebcb15d904942d0e7dd5c0d38995305c1435fd20c556e52f15d0",
            "T_Month11.zip/T_60.TXT": "fbd3c490faf54998431eac8040cded59a204c823459f5f347815873ef4f8f51a",
            "T_Month11.zip/T_70.TXT": "b377aadc883c800486d4646446175d7014a498a15e524b37fba986e16baee202",
            "T_Month11.zip/T_80.TXT": "0ff57e21bb6e28f759ffe6044ee52eda4f6a15a477c5085d286854ab9c84fc15",
            "T_Month11.zip/T_90.TXT": "b3d1b3109ee195b047555b4348a066f0d51e6deb971f1c83c27e7be434fd093d",
            "T_Month11.zip/T_95.TXT": "d7fa865396774c2ca93b47aff297ac800082f1c81a3059c6e23998b3b263ef14",
            "T_Month11.zip/T_99.TXT": "b5e33ac1dfad9841e932bbadfee049e1df73b13ef4e24c8306bdd5c8a13f296b",
            "T_Month11.zip/T_mean.TXT": "1ef31ecf122ca6abe7b9ea57d1198bce269def7514b8386b2116ad6869d10d82",
            "T_Month11.zip/T_std.TXT": "5793b04585f36ed86a74c1dac2c732a8143f554e56180d0ff190ed91a29fba22",
            "T_Month11.zip/Z_ground.TXT": "26b1a93d76b228ba86389a8db83662b80b3cdd08d8f5160d5a85b65c659bada6",
            "V_Month11.zip/VSCH.TXT": "3d7ad468710dc94e6337a2bda16dd40f63b1b8039729cb8e3447daaa8a7e2b6c",
            "V_Month11.zip/V_01.TXT": "a6509cd0948b837e89bea73869a5bfa7ea56786bb0d60691ba1416480e90d7bd",
            "V_Month11.zip/V_02.TXT": "60fd297474761b6a6690feab07ed4c0760947ca0d05c995ac1705218bfe78c5a",
            "V_Month11.zip/V_03.TXT": "76cfb81d3fa208be4e14aa17e81fd0d8dc3540bf7b8dce3d3f169875e3b7bdf4",
            "V_Month11.zip/V_05.TXT": "b7bf97a39b785769abe76b9e6c1a1aa4128d53e84910adf5cedd4455be606733",
            "V_Month11.zip/V_1.TXT": "137b692c1ce86c6e5b2bbf81f8cd33377d317cf48a99423fa2653dd1eef0ff4c",
            "V_Month11.zip/V_10.TXT": "776a2b789aa90828580a5df41150026b3e019835cda936c37cee6b4f48608e6e",
            "V_Month11.zip/V_2.TXT": "d1c6ae06f752c886097a1736d5c0c546f26a5f8efc6db39d5b41339824f02db5",
            "V_Month11.zip/V_20.TXT": "c56020302ae34b79603df61f4a75e70684b4266b1c5afcf375111d98275607fa",
            "V_Month11.zip/V_3.TXT": "554c4da81f63739aa52f8099c1c70af7fdd1fe1fd15af131cf1f77936fab6e32",
            "V_Month11.zip/V_30.TXT": "a66f51405ac71b668a13965087b8643230ff838930944a4d23d46cc4d2b22852",
            "V_Month11.zip/V_5.TXT": "e3eda06519de0489630410ed307add537281deafe370415c4e096ff497def7a0",
            "V_Month11.zip/V_50.TXT": "243208bd5df4809e5c58828a697a03bcd710ba10ffe331b6668f5f440bb7beb9",
            "V_Month11.zip/V_60.TXT": "fc206b75fdc835846e876ef6a82b751636aff8042aac805a1d6e550b49b62404",
            "V_Month11.zip/V_70.TXT": "33f9f266824e7f2cedd1563d8cd8b56a022520a717d6e203c5d6638bacafba2a",
            "V_Month11.zip/V_80.TXT": "85919cd9f63913c20a076788d439b26c95ddd3199a9a4fef0d703c26b57accbc",
            "V_Month11.zip/V_90.TXT": "1643c98f8d2df7388969299b6a0d8e114899040fd5c7077e1e15444fe024138c",
            "V_Month11.zip/V_95.TXT": "5e942493bfdcd17c23eaa946ff10bdf9a13be642220f2334366f546107f4d714",
            "V_Month11.zip/V_99.TXT": "a9072d836b77a808aa544f65029b1fa99004dba08b666bff4890adb47a419b49",
            "V_Month11.zip/V_mean.TXT": "ec4ee51f3d614ecc251764e21fff99794d1e6436164a25eaeea3e3cf2d57f18d",
            "V_Month11.zip/V_std.TXT": "3071c5fc7e07b2401812ce9cdde404be82a02c76c49017bf8df9844891c2c13d",
            "V_Month11.zip/Z_ground.TXT": "26b1a93d76b228ba86389a8db83662b80b3cdd08d8f5160d5a85b65c659bada6",
        },
    ),
}
DATASETS.update(_P2145)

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


_P2145_MONTH_PART = {2: "p2145-m02", 5: "p2145-m05", 8: "p2145-m08", 11: "p2145-m11"}


def _p2145_maps(ds: str, suffix: str, probabilities: tuple, download: bool) -> dict:
    from decimal import Decimal

    from academic_core.domain.circuits.satcom.climatic_maps import p2145_grid

    def loader(member: str):
        return lambda: p2145_grid(read_member_text(ds, member, download=download), f"{ds}/{member}")
    ensure_member(ds, f"P_{suffix}.zip/Z_ground.TXT", download=download)
    exceeded = {q: LazyGrids({Decimal(p): loader(f"{q}_{suffix}.zip/{q}_{s}.TXT") for p, s in probabilities})
                for q in ("P", "T", "RHO", "V")}
    scale = {"P": "PSCH", "T": "TSCH", "RHO": "VSCH", "V": "VSCH"}
    fields = {}
    for q in ("P", "T", "RHO", "V"):
        fields[(q, "mean")] = loader(f"{q}_{suffix}.zip/{q}_mean.TXT")
        fields[(q, "std")] = loader(f"{q}_{suffix}.zip/{q}_std.TXT")
        fields[(q, "scale_height")] = loader(f"{q}_{suffix}.zip/{scale[q]}.TXT")
    fields["z_ground"] = loader(f"P_{suffix}.zip/Z_ground.TXT")
    return {"exceeded": exceeded, "fields": LazyGrids(fields)}


def load_p2145_annual(*, download: bool = True) -> dict:
    """P.2145-0 anual: {"exceeded": {"P"|"T"|"RHO"|"V" → {p (Decimal) → ItuGrid}},
    "fields": {(magnitud, "mean"|"std"|"scale_height") → ItuGrid, "z_ground" → ItuGrid}}, bajo demanda."""
    from academic_core.domain.circuits.satcom.climatic_maps import ANNUAL_PROBABILITIES
    return _p2145_maps("p2145-annual", "Annual", ANNUAL_PROBABILITIES, download)


def load_p2145_monthly(month: int, *, download: bool = True) -> dict:
    """P.2145-0 del mes ``month``: como ``load_p2145_annual`` con las probabilidades mensuales.
    Solo están registrados febrero, mayo, agosto y noviembre (los de la hoja oficial)."""
    from academic_core.domain.circuits.satcom.climatic_maps import MONTHLY_PROBABILITIES
    if month not in _P2145_MONTH_PART:
        raise ItuMapsError(f"P.2145: el mes {month!r} no está registrado (solo 2, 5, 8 y 11)")
    return _p2145_maps(_P2145_MONTH_PART[month], f"Month{month:02d}", MONTHLY_PROBABILITIES, download)


def load_p2145_weibull(*, download: bool = True) -> LazyGrids:
    """P.2145-0 Part 14: {"k", "lambda", "vsch", "z_ground"} → ItuGrid, bajo demanda."""
    from academic_core.domain.circuits.satcom.climatic_maps import p2145_grid
    ds = "p2145-weibull"
    names = {"k": "kV.TXT", "lambda": "lambdaV.TXT", "vsch": "VSCH.TXT", "z_ground": "Z_ground.TXT"}
    ensure_member(ds, "Weibull_Annual.zip/kV.TXT", download=download)

    def loader(member: str):
        return lambda: p2145_grid(read_member_text(ds, member, download=download), f"{ds}/{member}")
    return LazyGrids({k: loader(f"Weibull_Annual.zip/{v}") for k, v in names.items()})

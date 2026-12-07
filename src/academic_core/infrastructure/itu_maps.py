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


def _read_member(zf: zipfile.ZipFile, member: str) -> bytes:
    parts = member.split("/")
    data = None
    current = zf
    for k, part in enumerate(parts):
        try:
            data = current.read(part)
        except KeyError:
            raise ItuMapsError(f"falta {part!r} en el ZIP")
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
        data = _read_member(zf, member)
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

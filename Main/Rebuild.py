#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
M3U Ultra Repair & Rebuilder
Однострочный M3U -> два полноценных M3U-файла.

Без проверки доступности потоков.
Без дедупликации.
Без удаления альтернативных источников.
"""

from pathlib import Path
import re
import sys
import logging


# ============================================================
# НАСТРОЙКИ
# ============================================================

OUTPUT_DIR = Path("Main/Work/Output")
LOG_DIR = Path("Main/Work/Logs")

PART_1_NAME = "repus_part_1.m3u"
PART_2_NAME = "repus_part_2.m3u"

# Максимально равномерное деление по количеству каналов.
# Записи никогда не разделяются между файлами.


# ============================================================
# ИСХОДНЫЙ ПЛЕЙЛИСТ
# ============================================================

RAW_M3U = r"""
#EXTM3U #EXTINF:-1 tvg-id="pervy" tvg-logo="https://iptvx.one/picons/pervy.png" group-title="Общественные",Первый канал HD https://flussonic.mkpnet.ru/tv-6627128383f0f7a9/video.m3u8 #EXTINF:-1 tvg-id="pervy" tvg-logo="https://iptvx.one/picons/pervy.png" group-title="Общественные",Первый канал HD (2) #EXTVLCOPT:http-user-agent=Mozilla/5.0 WINK/1.31.1 (AndroidTV/7.1.1) HlsWinkPlayer https://stream8.cinerama.uz/1214/tracks-v1a1/mono.m3u8 #EXTINF:-1 tvg-id="rossia1" tvg-logo="https://iptvx.one/picons/rossia1.png" group-title="Общественные",Россия 1 HD https://live.smotrim.ru/vgtrk/0/russia1-hd/index.m3u8 #EXTINF:-1 tvg-id="rossia1" tvg-logo="https://iptvx.one/picons/rossia1.png" group-title="Общественные",Россия 1 HD (2) https://live.smotrim.ru/vgtrk/0/russia1-hd/1080p.m3us #EXTINF:-1 tvg-id="rossia1" tvg-logo="https://iptvx.one/picons/rossia1.png" group-title="Общественные",Россия 1 HD (3) https://stream.smotrim.ru/hls2/russia_hd/playlist_6.m3u8 #EXTINF:-1 tvg-logo="https://i.imgur.com/DtQX5P2.png" group-title="Федеральные",НТВ HD https://bl.rutube.ru/livestream/c37cd74192c6bc3d6cd6077c0c4fd686/index.m3u8?s=z8X03RM-8_EDRJwhelGk4w&e=2092917167&scheme=https #EXTINF:-1 tvg-logo="https://i.imgur.com/DtQX5P2.png" group-title="Федеральные",НТВ HD (2) https://cdn.ntv.ru/ntv0/playlist.m3u8 #EXTINF:-1 tvg-logo="https://i.imgur.com/DtQX5P2.png" group-title="Федеральные",НТВ HD (3) http://cdn.ntv.ru/ntv0_hd/playlist.m3u8 #EXTINF:-1 tvg-logo="https://i.imgur.com/DtQX5P2.png" group-title="Федеральные",НТВ HD (4) http://cdn2.ntv.ru/ntv0_hd/playlist.m3u8 #EXTINF:-1 tvg-id="tnt" tvg-logo="https://iptvx.one/picons/tnt.png" group-title="Развлекательные" ,ТНТ HD http://s7.merlive.am/tnthd/index.m3u8 #EXTINF:-1 tvg-logo="https://i.imgur.com/1IqCGe9.png" group-title="Федеральные",Первый канал #EXTVLCOPT:http-user-agent=Mozilla/5.0 WINK/1.31.1 (AndroidTV/7.1.1) HlsWinkPlayer https://zabava-htlive.cdn.ngenix.net/hls/CH_1TVSD/variant.m3u8 #EXTINF:-1 tvg-logo="https://i.imgur.com/Osd2JHL.png" group-title="Федеральные",Россия 1 #EXTVLCOPT:http-user-agent=Mozilla/5.0 WINK/1.31.1 (AndroidTV/7.1.1) HlsWinkPlayer https://zabava-htlive.cdn.ngenix.net/hls/CH_RUSSIA1/variant.m3u8 #EXTINF:-1 tvg-logo="https://i.imgur.com/DtQX5P2.png" group-title="Федеральные",НТВ #EXTVLCOPT:http-user-agent=Mozilla/5.0 WINK/1.31.1 (AndroidTV/7.1.1) HlsWinkPlayer https://zabava-htlive.cdn.ngenix.net/hls/CH_NTV/variant.m3u8 #EXTINF:-1 tvg-logo="https://i.imgur.com/DtQX5P2.png" group-title="Федеральные",НТВ Мир http://85.117.61.97:8000/play/a01u/index.m3u8 #EXTINF:-1 tvg-logo="https://i.imgur.com/DtQX5P2.png" group-title="Федеральные",НТВ Сериал http://cdn.ntv.ru/th_serial/mono.m3u8 #EXTINF:-1 tvg-logo="https://i.imgur.com/DtQX5P2.png" group-title="Федеральные",НТВ Хит http://cdn.ntv.ru/th_hit/tracks-v1a1/playlist.m3u8 #EXTINF:-1 tvg-logo="https://i.imgur.com/DtQX5P2.png" group-title="Федеральные", НТВ-Право http://cdn.ntv.ru/th_pravo/tracks-v1a1/mono.m3u8 #EXTINF:-1 tvg-logo="https://i.imgur.com/DtQX5P2.png" group-title="Федеральные", НТВ-Стиль http://cdn.ntv.ru/th_style/tracks-v1a1/playlist.m3u8 #EXTINF:-1 tvg-logo="https://i.imgur.com/u8Q69D9.png" group-title="Федеральные",Пятый канал #EXTVLCOPT:http-user-agent=Mozilla/5.0 WINK/1.31.1 (AndroidTV/7.1.1) HlsWinkPlayer https://zabava-htlive.cdn.ngenix.net/hls/CH_5TV/variant.m3u8 #EXTINF:-1 tvg-logo="https://i.imgur.com/u8Q69D9.png" group-title="Федеральные",Пятый канал (2) https://flussonic.mkpnet.ru/tv-a5ff8c7a86c8b951/video.m3u8 #EXTINF:-1 tvg-logo="https://i.imgur.com/QyZvT3e.png" group-title="Федеральные",ОТР #EXTVLCOPT:http-user-agent=Mozilla/5.0 WINK/1.31.1 (AndroidTV/7.1.1) HlsWinkPlayer https://zabava-htlive.cdn.ngenix.net/hls/CH_OTR/variant.m3u8 #EXTINF:-1 tvg-id="tvcentr" tvg-logo="https://iptvx.one/picons/tvcentr.png" group-title="Федеральные",ТВ Центр http://tvc-hls.cdnvideo.ru/tvc-res/smil:vd9221_2.smil/playlist.m3u8 #EXTINF:-1 tvg-logo="https://i.imgur.com/ZP0D6Rd.png" group-title="Федеральные",ТВ Центр (2) #EXTVLCOPT:http-user-agent=Mozilla/5.0 WINK/1.31.1 (AndroidTV/7.1.1) HlsWinkPlayer https://zabava-htlive.cdn.ngenix.net/hls/CH_TVC/variant.m3u8 #EXTINF:-1 tvg-logo="http://epg.it999.ru/img2/726.png" group-title="Федеральные",МИР #EXTVLCOPT:http-user-agent=WINK/1.44.1 (AndroidTV/9) HlsWinkPlayer https://hls-mirtv.cdnvideo.ru/mirtv-parampublish/mirtv_2500/tracks-v1a1/mono.m3u8 #EXTINF:-1 tvg-logo="https://i.imgur.com/L2slsbG.png" group-title="Федеральные",МИР (2) #EXTVLCOPT:http-user-agent=Mozilla/5.0 WINK/1.31.1 (AndroidTV/7.1.1) HlsWinkPlayer https://zabava-htlive.cdn.ngenix.net/hls/CH_MIR/variant.m3u8 #EXTINF:-1 tvg-logo="https://iptvx.one/picons/mir24.png" group-title="Информационные",Мир 24 http://hls.mirtv.cdnvideo.ru/mirtv-parampublish/mir24_2500/playlist.m3u8 #EXTINF:-1 tvg-logo="http://epg.it999.ru/img2/2078.png" group-title="Федеральные",МИР 24 (2) #EXTVLCOPT:http-user-agent=Mozilla/5.0 WINK/1.31.1 (AndroidTV/7.1.1) HlsWinkPlayer https://hls-mirtv.cdnvideo.ru/mirtv-parampublish/mir24_2500/tracks-v1a1/mono.m3u8 #EXTINF:-1 tvg-id="rossia-24" tvg-logo="https://iptvx.one/picons/rossia-24.png" group-title="Федеральные" ,Россия 24 https://live.smotrim.ru/vgtrk/0/russia24-hd/index.m3u8 #EXTINF:-1 tvg-id="rossia-24" tvg-logo="https://iptvx.one/picons/rossia-24.png" group-title="Федеральные" ,Россия 24 (2) https://live.smotrim.ru/vgtrk/0/russia24-hd/1080p.m3u8 #EXTINF:-1 tvg-id="rossia-24" tvg-logo="https://iptvx.one/picons/rossia-24.png" group-title="Федеральные" ,Россия 24 (3) https://stream.smotrim.ru/hls2/russia_24/playlist_3.m3u8 #EXTINF:-1 tvg-logo="https://i.imgur.com/tpqsFzm.png" group-title="Информационные",Россия 24 (4) https://bl.rutube.ru/livestream/ad6ba2e9e587406b29978b861b7b7dd1/index.m3u8?s=xEOUZ1WNalhGzZxFKyhgnA&e=2092919233&scheme=https #EXTINF:-1 tvg-logo="https://i.imgur.com/tpqsFzm.png" group-title="Информационные",Россия 24 (5) #EXTVLCOPT:http-user-agent=Mozilla/5.0 WINK/1.31.1 (AndroidTV/7.1.1) HlsWinkPlayer https://stream8.cinerama.uz/1021/tracks-v1a1/mono.m3u8 #EXTINF:-1 tvg-logo="https://i.imgur.com/S12gaLc.png" group-title="Культура",Россия К https://live.smotrim.ru/vgtrk/0/kultura-hd/index.m3u8 #EXTINF:-1 tvg-logo="https://i.imgur.com/S12gaLc.png" group-title="Культура",Россия К (2) https://live.smotrim.ru/vgtrk/0/kultura-hd/track_105_319a299f/chunklist.m3u8 #EXTINF:-1 tvg-logo="https://i.imgur.com/S12gaLc.png" group-title="Культура",Россия К (3) http://flussonic.mkpnet.ru/tv-111deaa2142146ee/video.m3u8 #EXTINF:-1 tvg-logo="https://i.imgur.com/S12gaLc.png" group-title="Культура",Россия К (4) #EXTVLCOPT:http-user-agent=Mozilla/5.0 WINK/1.31.1 (AndroidTV/7.1.1) HlsWinkPlayer https://zabava-htlive.cdn.ngenix.net/hls/CH_RUSSIAK/variant.m3u8 #EXTINF:-1 tvg-logo="https://i.imgur.com/18TRzYV.png" group-title="Развлекательные",РЕН ТВ #EXTVLCOPT:http-user-agent=Mozilla/5.0 WINK/1.31.1 (AndroidTV/7.1.1) HlsWinkPlayer https://zabava-htlive.cdn.ngenix.net/hls/CH_RENTV/variant.m3u8 #EXTINF:-1 tvg-logo="https://i.imgur.com/y9bpqUD.png" group-title="Развлекательные",СТС Премьера #EXTVLCOPT:http-user-agent=Mozilla/5.0 WINK/1.31.1 (AndroidTV/7.1.1) HlsWinkPlayer https://zabava-htlive.cdn.ngenix.net/hls/CH_STS/variant.m3u8 #EXTINF:-1 tvg-logo="https://i.imgur.com/y9bpqUD.png" group-title="Развлекательные",СТС https://streaming.televizor-24-tochka.ru/live/296.m3u8 #EXTINF:-1 tvg-logo="data:image/svg+xml,<svg xmlns="http://www.w3.org/2000/svg" group-title="Развлекательные",СТС Love https://flussonic.mkpnet.ru/tv-b9f0884f9a81b8c6/video.m3u8 #EXTINF:-1 tvg-logo="data:image/svg+xml,<svg xmlns="http://www.w3.org/2000/svg" group-title="Развлекательные",СТС Love (2) #EXTVLCOPT:http-user-agent=Mozilla/5.0 WINK/1.31.1 (AndroidTV/7.1.1) HlsWinkPlayer https://zabava-htlive.cdn.ngenix.net/hls/CH_STSLOVE/variant.m3u8 #EXTINF:-1 tvg-logo="https://i.imgur.com/y9bpqUD.png" group-title="Развлекательные",СТС Kids https://flussonic.mkpnet.ru/tv-4af112c31b77e2a8/video.m3u8 #EXTINF:-1 tvg-logo="https://i.imgur.com/y9bpqUD.png" group-title="Развлекательные",СТС Kids (2) http://s7.merlive.am/STSkids/index.m3u8 #EXTINF:-1 tvg-logo="https://i.imgur.com/y9bpqUD.png" group-title="Развлекательные", СТС Int. http://178.134.1.158:8081/CTC/index.m3u8 #EXTINF:-1 tvg-logo="https://i.imgur.com/e8wlMIt.png" group-title="Развлекательные",Домашний http://flussonic.mkpnet.ru/tv-b515ccce67923f8a/video.m3u8 #EXTINF:-1 tvg-logo="https://i.imgur.com/e8wlMIt.png" group-title="Развлекательные",Домашний (2) #EXTVLCOPT:http-user-agent=Mozilla/5.0 WINK/1.31.1 (AndroidTV/7.1.1) HlsWinkPlayer https://zabava-htlive.cdn.ngenix.net/hls/CH_DOMASHNIY/variant.m3u8 #EXTINF:-1 tvg-logo="https://i.imgur.com/JLAvq8O.png" group-title="Развлекательные",ТВ3 https://flussonic.mkpnet.ru/tv-b9ddf7deb3d25757/video.m3u8 #EXTINF:-1 tvg-logo="https://i.imgur.com/JLAvq8O.png" group-title="Развлекательные",ТВ3 #EXTVLCOPT:http-user-agent=Mozilla/5.0 WINK/1.31.1 (AndroidTV/7.1.1) HlsWinkPlayer https://zabava-htlive.cdn.ngenix.net/hls/CH_TV3/variant.m3u8 #EXTINF:-1 tvg-logo="https://i.imgur.com/rS11zVB.png" group-title="Развлекательные",Пятница! http://31.131.141.195:8000/play/2060/index.m3u8 #EXTINF:-1 tvg-logo="https://i.imgur.com/rS11zVB.png" group-title="Развлекательные",Пятница! (2) #EXTVLCOPT:http-user-agent=Mozilla/5.0 WINK/1.31.1 (AndroidTV/7.1.1) HlsWinkPlayer https://zabava-htlive.cdn.ngenix.net/hls/CH_PYATNIZZA/variant.m3u8 #EXTINF:-1 tvg-logo="http://epg.it999.ru/img2/897.png" group-title="Музыкальные",Муз ТВ http://s7.merlive.am/muztv/index.m3u8 #EXTINF:-1 tvg-logo="http://epg.it999.ru/img2/897.png" group-title="Музыкальные",Муз ТВ (2) https://bl.rutube.ru/livestream/df6fe73494a26f74da51573fd97b9baa/index.m3u8?s=cZErvQ5y8uiXgBmShSZZuA&e=2092919251&scheme=https #EXTINF:-1 tvg-logo="http://epg.it999.ru/img2/897.png" group-title="Музыкальные",Муз ТВ (3) #EXTVLCOPT:http-user-agent=Mozilla/5.0 WINK/1.31.1 (AndroidTV/7.1.1) HlsWinkPlayer https://stream8.cinerama.uz/1200/tracks-v1a1/mono.m3u8 #EXTINF:-1 group-title="Кино и сериалы", RU.TV http://flussonic.mkpnet.ru/tv-64b2c4ff13365817/video.m3u8 #EXTINF:-1 group-title="Кино и сериалы", RU.TV (2) http://s7.merlive.am/RUTV/index.m3u8 #EXTINF:-1 tvg-id="zvezda" tvg-logo="https://iptvx.one/picons/zvezda.png" group-title="Общественные" ,Звезда http://tvchannelstream1.tvzvezda.ru/cdn/tvzvezda/playlist_hdhigh.m3u8 #EXTINF:-1 tvg-logo="https://i.imgur.com/c0L0ncA.png" group-title="Военно-патриотические",Звезда (2) #EXTVLCOPT:http-user-agent=Mozilla/5.0 WINK/1.31.1 (AndroidTV/7.1.1) HlsWinkPlayer https://zabava-htlive.cdn.ngenix.net/hls/CH_ZVEZDA/variant.m3u8 #EXTINF:-1 tvg-id="tnt" tvg-logo="https://iptvx.one/picons/tnt.png" group-title="Развлекательные" ,ТНТ https://bl.rutube.ru/livestream/546602986e6a424d74d594876ddb3f04/index.m3u8?s=M9H6z-O74nqbdC30HqutIw&e=2070623480&scheme=https #EXTINF:-1 tvg-logo="https://i.imgur.com/1WqIPOB.png" group-title="Развлекательные",ТНТ (2) #EXTVLCOPT:http-user-agent=Mozilla/5.0 WINK/1.31.1 (AndroidTV/7.1.1) HlsWinkPlayer https://zabava-htlive.cdn.ngenix.net/hls/CH_TNT/variant.m3u8 #EXTINF:-1 tvg-id="tnt4" tvg-logo="https://iptvx.one/picons/tnt4.png" group-title="Развлекательные",ТНТ4 https://flussonic.mkpnet.ru/tv-5f6d3cfda1af8989/video.m3u8 #EXTINF:-1 tvg-id="tnt4" tvg-logo="https://iptvx.one/picons/tnt4.png" group-title="Развлекательные",ТНТ4 (2) https://fs.uplink.kz/tnt4/mono.m3u8?token=onlinetv2 #EXTINF:-1 tvg-id="tnt4" tvg-logo="https://iptvx.one/picons/tnt4.png" group-title="Развлекательные",ТНТ4 (3) #EXTVLCOPT:http-user-agent=Mozilla/5.0 WINK/1.31.1 (AndroidTV/7.1.1) HlsWinkPlayer https://zabava-htlive.cdn.ngenix.net/hls/CH_TNT4/variant.m3u8 #EXTINF:-1 tvg-id="che" tvg-logo="https://iptvx.one/picons/che.png" group-title="Развлекательные",ЧЕ! http://176.118.197.101/Che/index.m3u8 #EXTINF:-1 tvg-id="che" tvg-logo="https://iptvx.one/picons/che.png" group-title="Развлекательные",ЧЕ! (2) #EXTVLCOPT:http-user-agent=Mozilla/5.0 WINK/1.31.1 (AndroidTV/7.1.1) HlsWinkPlayer https://zabava-htlive.cdn.ngenix.net/hls/CH_PERETZ/variant.m3u8 #EXTINF:-1 tvg-id="yu" tvg-logo="https://iptvx.one/picons/yu.png" group-title="Развлекательные",Ю http://flussonic.mkpnet.ru/tv-3b21847ece4b1c19/video.m3u8 #EXTINF:-1 tvg-id="yu" tvg-logo="https://iptvx.one/picons/yu.png" group-title="Развлекательные",Ю (2) #EXTVLCOPT:http-user-agent=Mozilla/5.0 WINK/1.31.1 (AndroidTV/7.1.1) HlsWinkPlayer https://zabava-htlive.cdn.ngenix.net/hls/CH_U/variant.m3u8 #EXTINF:-1 tvg-id="super" tvg-logo="https://iptvx.one/picons/subbota.png" group-title="Развлекательные",Суббота! http://flussonic.mkpnet.ru/tv-2e0a7cc949958b60/video.m3u8 #EXTINF:-1 tvg-id="super" tvg-logo="https://iptvx.one/picons/subbota.png" group-title="Развлекательные",Суббота! (2) #EXTVLCOPT:http-user-agent=ExoplayerDemo/3.6 (Linux;Android 9) ExoPlayerLib/2.9.6 https://bl.rutube.ru/livestream/310744c10a5809da38aa445c952976da/index.m3u8?e=2066519758&s=dmUf6BUQzDBTwtQOseAfog&scheme=https #EXTINF:-1 tvg-id="super" tvg-logo="https://iptvx.one/picons/subbota.png" group-title="Развлекательные",Суббота! (3) #EXTVLCOPT:http-user-agent=WINK/1.40.1 (AndroidTV/9) HlsWinkPlayer https://zabava-htlive.cdn.ngenix.net/hls/CH_SUPER/variant.m3u8 #EXTINF:-1 tvg-id="tnt4" tvg-logo="https://iptvx.one/picons/tnt4.png" group-title="Развлекательные",ТНТ4 #EXTVLCOPT:http-user-agent=Mozilla/5.0 WINK/1.31.1 (AndroidTV/7.1.1) HlsWinkPlayer https://zabava-htlive.cdn.ngenix.net/hls/CH_TNT4/variant.m3u8 #EXTINF:-1 tvg-id="2na2" tvg-logo="https://iptvx.one/picons/2na2.png" group-title="Развлекательные",2x2 http://185.23.80.23:8080/2x2/index.m3u8 #EXTINF:-1 tvg-id="2na2" tvg-logo="https://iptvx.one/picons/2na2.png" group-title="Развлекательные",2x2 (2) #EXTVLCOPT:http-user-agent=Mozilla/5.0 WINK/1.31.1 (AndroidTV/7.1.1) HlsWinkPlayer https://zabava-htlive.cdn.ngenix.net/hls/CH_2X2/variant.m3u8 #EXTINF:-1 tvg-id="2na2" tvg-logo="https://iptvx.one/picons/2na2.png" group-title="Развлекательные",2x2 (3) http://176.118.197.101/2x2/index.m3u8 #EXTINF:-1 tvg-id="solnce" tvg-logo="https://iptvx.one/picons/solnce.png" group-title="Детские",Солнце http://tv.mediacdn.ru/live/solntse/playlist_3000k.m3u8 #EXTINF:-1 tvg-id="solnce" tvg-logo="https://iptvx.one/picons/solnce.png" group-title="Детские",Солнце http://tv.mediacdn.ru/live/solntse/playlist.m3u8 #EXTINF:-1 tvg-id="solnce" tvg-logo="https://iptvx.one/picons/solnce.png" group-title="Детские",Солнце #EXTVLCOPT:http-user-agent=Mozilla/5.0 WINK/1.31.1 (AndroidTV/7.1.1) HlsWinkPlayer http://zabava-htlive.cdn.ngenix.net/hls/CH_DISNEY/variant.m3u8 #EXTINF:-1 group-title="Популярные" tvg-logo="https://naggdd.github.io/iptv/logos/dom_kino.png",Дом Кино #EXTVLCOPT:http-user-agent=Mozilla/5.0 WINK/1.31.1 (AndroidTV/7.1.1) HlsWinkPlayer https://stream8.cinerama.uz/1054/tracks-v1a1/mono.m3u8 #EXTINF:-1 group-title="Популярные" tvg-logo="https://naggdd.github.io/iptv/logos/dom_kino.png",Дом Кино (2) https://fs.uplink.kz/dom_kino/mono.m3u8?token=onlinetv2 #EXTINF:-1 group-title="Популярные" tvg-logo="https://naggdd.github.io/iptv/logos/ru_roman.png",Русский роман https://flussonic.mkpnet.ru/tv-c90a71c34cc779ac/video.m3u8 #EXTINF:-1 group-title="Популярные" tvg-logo="https://naggdd.github.io/iptv/logos/ru_roman.png",Русский роман (2) https://vod.tuva.ru/rusroman/index.m3u8 #EXTINF:-1 group-title="Популярные" tvg-logo="https://naggdd.github.io/iptv/logos/ru_detectiv.png", Русский детектив https://flussonic.mkpnet.ru/tv-2997fed720614567/video.m3u8 #EXTINF:-1 group-title="Популярные" tvg-logo="https://naggdd.github.io/iptv/logos/mosfilm.png", Мосфильм Золотая коллекция http://185.121.1.163:8083/Mosfilm/index.m3u8 #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы", Красная линия http://s55766.cdn.ngenix.net/s55766-media-origin/rline_high/index.m3u8 #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы", Продвижение http://origin5.mediacdn.ru/live/prodvizhenie_new/index.m3u8 #EXTINF:-1 tvg-logo="https://iptvx.one/picons/izvestia.png" group-title="Общественные",Известия http://hls-igi.cdnvideo.ru/igi/igi_sq/playlist.m3u8 #EXTINF:-1 tvg-logo="https://iptvx.one/picons/izvestia.png" group-title="Информационные",Известия HD #EXTVLCOPT:http-user-agent=Mozilla/5.0 WINK/1.31.1 (AndroidTV/7.1.1) HlsWinkPlayer http://s20441.cdn.ngenix.net/hls/CH_R49_MGTK/variant.m3u8 #EXTINF:-1 group-title="Кино и сериалы",Союзный http://souzny.mediacdn.ru/cdn/souzny/tracks-v1a1/mono.ts.m3u8 #EXTINF:-1 group-title="Кино и сериалы",Союзный (2) https://souzny.mediacdn.ru/cdn/souzny/playlist.m3u8 #EXTINF:-1 group-title="Кино и сериалы",Эхо ТВ http://live-echotv.cdnvideo.ru/echotv/echotv.sdp/playlist.m3u8 #EXTINF:-1 group-title="Кино и сериалы",Кино ТВ https://vod.tuva.ru/kinotv/index.m3u8 #EXTINF:-1 group-title="Кино и сериалы",Ретро http://176.118.197.101/Retro/mono.m3u8 #EXTINF:-1 group-title="Популярные" tvg-logo="https://naggdd.github.io/iptv/logos/pobeda.png",Победа https://streaming.thestream.cyou/live/43.m3u8 #EXTINF:-1 tvg-id="sovkino" tvg-logo="https://iptvx.one/picons/sovkino.png" group-title="Кино и сериалы (Российские)" ,Советское кино http://stitch.teletarget.ru/vintera/sovietmovie/index.m3u8 #EXTINF:-1 tvg-logo="https://iptvx.one/picons/doverie.png" group-title="Москва",Москва Доверие #EXTVLCOPT:http-user-agent=IPTV http://dmi3y-tv.online/hls/zabava/region/MOS/CH_MOSKVADOVERIE.m3u8 #EXTINF:-1 group-title="Кино и сериалы", Звезда Плюс http://tvzvezda.bonus-tv.ru/cdn/zvezdaplus/mono.ts.m3u8 #EXTINF:-1 group-title="Кино и сериалы", Звезда Плюс (2) http://tvzvezda.bonus-tv.ru/cdn/zvezdaplus/tracks-v2a1/mono.ts.m3u8 #EXTINF:-1 group-title="Кино и сериалы", Т24 https://fs.uplink.kz/tehno_24/mono.m3u8?token=onlinetv2 #EXTINF:-1 group-title="Кино и сериалы", Кинопоказ https://stream8.cinerama.uz/1057/index.m3u8 #EXTINF:-1 group-title="Кино и сериалы", Наше новое кино https://stream8.cinerama.uz/1051/index.m3u8 #EXTINF:-1 group-title="Кино и сериалы", Кинопремьера http://185.121.1.163:8083/Kinopremyera/index.m3u8 #EXTINF:-1 group-title="Кино и сериалы", Кинопремьера (2) http://185.121.1.163:8083/Kinopremyera/index.m3u8 #EXTINF:-1 group-title="Кино и сериалы", Кинопремьера (2) https://stream8.cinerama.uz/1207/tracks-v1a1/mono.m3u8 #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы",Киноман http://185.121.1.163:8083/Kinoman/index.m3u8 #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы",Киномикс http://176.118.197.101/Kinomix/mono.m3u8 #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы",Киносвидание http://s7.merlive.am/Kinosvidanie/index.m3u8 #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы",Киносемья https://flussonic.mkpnet.ru/tv-6ce856c1beb9ee89/video.m3u8 #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы",Киносемья (2) http://185.121.1.163:8083/Kinosemya/index.m3u8 #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы",Киносерия https://fs.uplink.kz/kinoseria/mono.m3u8?token=onlinetv #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы",Киноужас http://s7.merlive.am/Kinoujas/index.m3u8 #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы",Кинохит https://flussonic.mkpnet.ru/tv-513b9c22f4277475/video.m3u8 #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы",Киносемья (2) http://185.121.1.163:8083/Kinosemya/index.m3u8 #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы",Мужское кино http://185.121.1.163:8083/MuzhskoeKino/index.m3u8 #EXTINF:-1 group-title="Кино и сериалы",Родное кино https://stream8.cinerama.uz/1052/tracks-v1a1/mono.m3u8 #EXTINF:-1 group-title="Кино и сериалы",Родное кино https://mfe02.cliptv.az/dash/Rodnoe_Kino_SDqw45yu.ism/playlist.mpd #EXTINF:-1 group-title="Кино и сериалы",Любимое кино http://s7.merlive.am/lubimoekino/index.m3u8 #EXTINF:-1 group-title="Кино и сериалы",Мир сериала http://85.117.61.84/mirseriala/index.m3u8 #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы",ТВ 21 http://178.134.1.158:8081/TVXXI/index.m3u8 #EXTINF:-1 tvg-logo="data:image/svg+xml,<svg xmlns="http://www.w3.org/2000/svg" width="28" height="28"><rect width="28" height="28" rx="3" fill="%230b1018"/><text x="14" y="19" font-size="10" text-anchor="middle" fill="%232a3848" font-family="monospace">TV</text></svg>" group-title="Общественные",Доверие https://stream.smotrim.ru/hls2/doverie/playlist_3.m3u8 #EXTINF:-1 tvg-logo="data:image/svg+xml,<svg xmlns="http://www.w3.org/2000/svg" width="28" height="28"><rect width="28" height="28" rx="3" fill="%230b1018"/><text x="14" y="19" font-size="10" text-anchor="middle" fill="%232a3848" font-family="monospace">TV</text></svg>" group-title="Общественные",Москва 24 #EXTVLCOPT:http-user-agent=Mozilla/5.0 WINK/1.31.1 (AndroidTV/7.1.1) HlsWinkPlayer https://rt-mos-htlive.cdn.ngenix.net/hls/CH_R04_OTT_MOSKOV24/variant.m3u8 #EXTINF:-1 tvg-logo="data:image/svg+xml,<svg xmlns="http://www.w3.org/2000/svg" width="28" height="28"><rect width="28" height="28" rx="3" fill="%230b1018"/><text x="14" y="19" font-size="10" text-anchor="middle" fill="%232a3848" font-family="monospace">TV</text></svg>" group-title="Общественные",Москва 24 https://stream.smotrim.ru/hls2/moscow_24/playlist_3.m3u8 #EXTINF:-1 tvg-logo="https://iptvx.one/picons/360-news.png" group-title="Информационные",360° Новости https://live-vgtrksmotrim.cdnvideo.ru/vgtrksmotrim/smotrim-live-04-srt.smil/playlist.m3u8 #EXTINF:-1 tvg-logo="https://iptvx.one/picons/rt-doc.png" group-title="Информационные",RTД http://rt-doc.rttv.com/dvr/rtdru/rtdru1080.m3u8 #EXTINF:-1 tvg-logo="https://iptvx.one/picons/rt-doc.png" group-title="Информационные",RTД (2) http://rt-doc.rttv.com/dvr/rtdru/rtdru720.m3u8 #EXTINF:-1 tvg-logo="https://iptvx.one/picons/vmeste-rf.png" group-title="Информационные",ВМЕСТЕ:РФ https://qcpdqumitwf.a.trbcdn.net/livemastersrt/pr4mw_lvie-vmesterf-srt.smil/playlist.m3u8 #EXTINF:-1 tvg-logo="https://iptvx.one/picons/lot-47.png" group-title="Информационные",Лен ТВ 24 #EXTVLCOPT:http-user-agent=Mozilla/5.0 WINK/1.31.1 (AndroidTV/7.1.1) HlsWinkPlayer https://rt-nw-spb-htlive.cdn.ngenix.net/hls/CH_R02_LENTVSD/variant.m3u8 #EXTINF:-1 tvg-logo="https://iptvx.one/picons/pervy-info-by.png" group-title="Информационные",Первый информационный https://edge50.dc.beltelecom.by/ngtrk/_definst_/smil:informacionnyy.smil/chunklist_w868240704_b5160000_sleng.m3u8 #EXTINF:-1 tvg-logo="https://iptvx.one/picons/rbk.png" group-title="Информационные",РБК http://online.video.rbc.ru/online/rbctvhd_1080p/index.m3u8 #EXTINF:-1 tvg-logo="https://upload.wikimedia.org/wikipedia/commons/thumb/7/70/TASS_Logo_(Cyrillic)_2017.svg/1200px-TASS_Logo_(Cyrillic)_2017.svg.png" group-title="Информационные",ТАСС https://tass-hls.servicecdn.ru/httpstreamer/tass-loop-main.stream/playlist.m3u8 #EXTINF:-1 tvg-logo="https://upload.wikimedia.org/wikipedia/commons/thumb/7/70/TASS_Logo_(Cyrillic)_2017.svg/1200px-TASS_Logo_(Cyrillic)_2017.svg.png" group-title="Информационные",ТАСС (2) https://tass-hls.servicecdn.ru/httpstreamer/tass-loop-main.stream_480p/playlist.m3u8 #EXTINF:-1 tvg-logo="https://i.imgur.com/18TRzYV.png" group-title="Развлекательные",Рен ТВ International http://178.134.1.158:8081/RENTV/index.m3u8 #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы", OVAA http://tv.tuva.ru/ovaa/index.m3u8 #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы", RTG http://178.124.153.123:44400/rtg #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы", TLC http://s7.merlive.am/tlc/index.m3u8 #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы",TVM Channel http://cdn-01.bonus-tv.ru/tvm_edge/tracks-v1a1/index.m3u8 #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы",.Black http://85.117.61.84/black/index.m3u8 #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы",.Red http://176.100.46.245:90/red/index.m3u8 #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы",Amedia 1 http://s7.merlive.am/Amedia1/index.m3u8 #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы",Amedia 2 http://flussonic.mkpnet.ru/tv-cad19a32f4a82824/video.m3u8 #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы",Amedia Hit http://85.117.61.97:8000/play/a015/index.m3u8 #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы",Amedia Hit http://flussonic.mkpnet.ru/tv-8f04998179283ee5/video.m3u8 #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы",Amedia Hit (2) http://85.117.61.97:8000/play/a015/index.m3u8 #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы",Amedia Hit (2) http://85.117.61.97:8000/play/a015/index.m3u8 #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы",Amedia Premium https://fs.uplink.kz/amedia_premium_hd/mono.m3u8?token=onlinetv2 #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы",Bollywood HD http://s7.merlive.am/Bollywood/index.m3u8 #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы",Bollywood HD (2) https://fs.uplink.kz/amedia_premium_hd/mono.m3u8?token=onlinetv #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы",Bollywood HD (2) https://fs.uplink.kz/amedia_premium_hd/mono.m3u8?token=onlinetv #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы",Cinema http://85.117.61.97:8000/play/a01a/index.m3u8 #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы",viju+ Comedy http://flussonic.mkpnet.ru/tv-c385ec3bab3a3605/video.m3u8 #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы",viju+ Megahit http://flussonic.mkpnet.ru/tv-3d1cedf99303d057/video.m3u8 #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы",viju+ Premiere http://flussonic.mkpnet.ru/tv-e107d21a90cb808f/video.m3u8 #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы", Romance http://91.205.196.7:8000/play/a03j #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы", Scream http://88.218.242.237:8001/Scream_HD #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы", Star Cinema http://s7.merlive.am/starsinema/index.m3u8 #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы",НСТ http://85.117.61.97:8000/play/a019/index.m3u8 #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы", Cartoon Network http://s7.merlive.am/CartoonNetwork/index.m3u8 #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы", Nickelodeon HD http://s7.merlive.am/Nickelodeon/index.m3u8 #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы", TiJi http://flussonic.mkpnet.ru/tv-3848dd8604a262e0/video.m3u8 #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы", Детский мир http://s7.merlive.am/DetskiMir/index.m3u8 #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы", Карусель #EXTVLCOPT:http-user-agent=Mozilla/5.0 WINK/1.31.1 (AndroidTV/7.1.1) HlsWinkPlayer https://zabava-htlive.cdn.ngenix.net/hls/CH_KARUSEL/variant.m3u8 #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы", Мама http://s7.merlive.am/mama/index.m3u8 #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы", Мульт http://85.117.61.97:8000/play/a01r/index.m3u8 #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы", Мультиландия http://flussonic.mkpnet.ru/tv-89530153f25733fe/video.m3u8 #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы", СуперГерои http://flussonic.mkpnet.ru/tv-66968914d630446e/video.m3u8 #EXTINF:-1 group-title="Детям" audio-track="rus", Тооку HD http://live-saha.cdnvideo.ru/saha/tooky/playlist.m3u8 #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы",Сити Эдем — КиноАРТ https://cityeden.catcast.tv/content/38398/index.m3u8?password=loganet #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы", Сити Эдем — КиноАзия https://cityeden.catcast.tv/content/34393/index.m3u8?password=loganet #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы", Сити Эдем — КиноДетектив https://cityeden.catcast.tv/content/41327/index.m3u8?password=loganet #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы", Сити Эдем — КиноДрама https://cityeden.catcast.tv/content/45269/index.m3u8?password=loganet #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы", Сити Эдем — КиноКлассика https://cityeden.catcast.tv/content/34185/index.m3u8?password=loganet #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы", Сити Эдем — КиноКомедия https://cityeden.catcast.tv/content/41331/index.m3u8?password=loganet #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы", Сити Эдем — КиноМистика https://cityeden.catcast.tv/content/40783/index.m3u8?password=loganet #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы", Сити Эдем — КиноСемья https://cityeden.catcast.tv/content/38128/index.m3u8?password=loganet #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы", Сити Эдем — КиноФантастика https://cityeden.catcast.tv/content/45268/index.m3u8?password=loganet #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы", Сити Эдем — КиноЭкшен https://cityeden.catcast.tv/content/41333/index.m3u8?password=loganet #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы", Сити Эдем — ТелеНовелла https://cityeden.catcast.tv/content/46209/index.m3u8?password=loganet #EXTINF:-1 tvg-logo="https://iptvx.one/picons/sony.png" group-title="Кино и сериалы", Сити Эдем — Христианский https://cityeden.catcast.tv/content/34246/index.m3u8?password=loganet #EXTINF:-1 group-title="Кино", Hollywood https://stream8.cinerama.uz/1443/index.m3u8 #EXTINF:-1 group-title="Кино", Телекафе https://stream8.cinerama.uz/1035/index.m3u8 #EXTINF:-1 group-title="Кинозалы Kinowalk", JTX https://kinowalk.hopto.org/jtxonline_live #EXTINF:-1 group-title="Кинозалы Kinowalk", Kinowalk https://kinowalk.hopto.org/kinowalk_live #EXTINF:-1 group-title="Кинозалы Kinowalk", Video_Prokat https://kinowalk.hopto.org/video_prokat_live #EXTINF:-1 group-title="Кинозалы Kinowalk", MovieToper https://kinowalk.hopto.org/movietoper_live #EXTINF:-1 group-title="Кинозалы Kinowalk", TimeToHorror https://kinowalk.hopto.org/timetohorror_live #EXTINF:-1 group-title="Кинозалы Kinowalk", Blockbusters Time https://kinowalk.hopto.org/blockbusterstime_live #EXTINF:-1 group-title="Кинозалы Kinowalk", VideoArsenal https://kinowalk.hopto.org/videoarsenal_live #EXTINF:-1 group-title="Кинозалы Kinowalk", Kino Jam https://kinowalk.hopto.org/kinojam_live #EXTINF:-1 group-title="Кинозалы Kinowalk", Scripach https://kinowalk.hopto.org/scripachtv_live #EXTINF:-1 group-title="Кинозалы Kinowalk", SeleCaoTV https://kinowalk.hopto.org/selecaotv_live #EXTINF:-1 group-title="Кинозалы Kinowalk", SeleCaoTV1 https://kinowalk.hopto.org/selecaotv1_live #EXTINF:-1 group-title="Кинозалы Kinowalk", SerialTV https://kinowalk.hopto.org/serialtv_live #EXTINF:-1 group-title="Кинозалы Kinowalk", Serial4u https://kinowalk.hopto.org/serial4u_live #EXTINF:-0 group-title="Кинозалы Kinowalk", VHS Forever https://kinowalk.hopto.org/vhs-forever_live #EXTINF:-0 group-title="Кинозалы Kinowalk", LampoTV https://kinowalk.hopto.org/lampotv_live #EXTINF:-1 group-title="Кинозалы Kinowalk", Комедии https://kinowalk.hopto.org/cmexye4ku_live #EXTINF:-1 group-title="Кинозалы Kinowalk", TopMoment https://kinowalk.hopto.org/topmoment_live #EXTINF:-1 group-title="Кинозалы Kinowalk", TopMoment Live https://kinowalk.hopto.org/topmomentlive_live #EXTINF:-1 group-title="Кинозалы Kinowalk", Назад в СССР https://kinowalk.hopto.org/backtotheussr_live #EXTINF:-1 group-title="Кинозалы Kinowalk", Cinema Time https://kinowalk.hopto.org/cinematime_live #EXTINF:-1 group-title="Кинозалы Kinowalk", Kycman https://kinowalk.hopto.org/kycman_live #EXTINF:-1 group-title="Кинозалы Kinowalk", KinoMix 1 https://kinowalk.hopto.org/yurich_kinomix_live #EXTINF:-1 group-title="Кинозалы Kinowalk", Тоха Киноман https://kinowalk.hopto.org/kinomania_stream_live
"""


# ============================================================
# LOGGING
# ============================================================

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.FileHandler(
            LOG_DIR / "rebuild.log",
            encoding="utf-8"
        ),
        logging.StreamHandler(sys.stdout)
    ]
)

logger = logging.getLogger("M3U_REBUILDER")


# ============================================================
# НОРМАЛИЗАЦИЯ ИСХОДНОГО ТЕКСТА
# ============================================================

def normalize_source(text: str) -> str:
    text = text.replace("\ufeff", "")
    text = text.replace("\r\n", "\n")
    text = text.replace("\r", "\n")

    # Убираем внешние пробелы, но не удаляем содержимое записей.
    return text.strip()


# ============================================================
# ИЗВЛЕЧЕНИЕ ЗАПИСЕЙ ИЗ ОДНОЙ СТРОКИ
# ============================================================

def split_records(source: str):
    """
    Разделяет однострочный плейлист по #EXTINF.

    Все записи сохраняются в исходном порядке.
    Дубликаты и альтернативные URL не удаляются.
    """

    source = normalize_source(source)

    positions = [
        match.start()
        for match in re.finditer(r"#EXTINF\s*:", source)
    ]

    if not positions:
        raise ValueError("Не обнаружены записи #EXTINF")

    records = []

    for index, start in enumerate(positions):
        end = (
            positions[index + 1]
            if index + 1 < len(positions)
            else len(source)
        )

        record = source[start:end].strip()

        if record:
            records.append(record)

    return records


# ============================================================
# ИЗВЛЕЧЕНИЕ URL
# ============================================================

URL_PATTERN = re.compile(
    r"https?://[^\s<>\"']+",
    re.IGNORECASE
)


def extract_stream_url(record: str):
    """
    В записи могут присутствовать URL логотипа и URL потока.
    Используем последний HTTP(S)-адрес как адрес потока.
    """

    matches = list(URL_PATTERN.finditer(record))

    if not matches:
        return None, record

    match = matches[-1]

    url = match.group(0).strip()
    prefix = record[:match.start()].strip()

    return url, prefix


# ============================================================
# ИСПРАВЛЕНИЕ EXTINF
# ============================================================

def repair_extinf(prefix: str) -> str:
    """
    Исправляет некорректные значения длительности
    и повреждённые SVG data URI в tvg-logo.
    """

    prefix = re.sub(
        r"#EXTINF\s*:\s*-0(?=\s|$)",
        "#EXTINF:-1",
        prefix
    )

    # Удаляем некорректный SVG data URI в tvg-logo.
    # Остальные атрибуты и название канала сохраняются.
    prefix = re.sub(
        r'tvg-logo="data:image/svg\+xml,.*?(?=\s+group-title=)',
        'tvg-logo=""',
        prefix,
        flags=re.IGNORECASE
    )

    # Удаляем лишние пробелы между частями записи.
    prefix = re.sub(r"[ \t]+", " ", prefix)

    return prefix.strip()


# ============================================================
# ОБРАБОТКА ОДНОЙ ЗАПИСИ
# ============================================================

def rebuild_record(record: str):
    """
    Формирует полноценную многострочную запись M3U.
    """

    url, prefix = extract_stream_url(record)

    if not url:
        logger.warning(
            "Пропущена запись без URL потока: %s",
            record[:120]
        )
        return None

    prefix = repair_extinf(prefix)

    if not prefix.startswith("#EXTINF:"):
        logger.warning("Некорректная запись EXTINF")
        return None

    # Извлекаем VLC-опции, если они присутствуют.
    options = re.findall(
        r"#EXTVLCOPT:[^\n#]*",
        prefix,
        flags=re.IGNORECASE
    )

    # Убираем опции из строки EXTINF.
    extinf = re.sub(
        r"#EXTVLCOPT:[^\n#]*",
        "",
        prefix,
        flags=re.IGNORECASE
    ).strip()

    # Защита от пустого названия.
    if "," not in extinf:
        extinf += ",Unknown channel"

    result = [extinf]

    for option in options:
        option = option.strip()
        if option:
            result.append(option)

    result.append(url)

    return "\n".join(result)


# ============================================================
# ПЕРЕСБОРКА ВСЕГО ПЛЕЙЛИСТА
# ============================================================

def rebuild_playlist(source: str):
    raw_records = split_records(source)

    logger.info(
        "Обнаружено исходных записей: %d",
        len(raw_records)
    )

    rebuilt = []

    for number, record in enumerate(raw_records, start=1):
        try:
            result = rebuild_record(record)

            if result:
                rebuilt.append(result)

        except Exception as error:
            logger.error(
                "Ошибка записи %d: %s",
                number,
                error
            )

    if not rebuilt:
        raise RuntimeError("Не удалось восстановить ни одной записи")

    logger.info(
        "Успешно пересобрано записей: %d",
        len(rebuilt)
    )

    return rebuilt


# ============================================================
# СОЗДАНИЕ ДВУХ ПОЛНОЦЕННЫХ M3U
# ============================================================

def save_two_parts(records):
    total = len(records)

    split_index = (total + 1) // 2

    part_1 = records[:split_index]
    part_2 = records[split_index:]

    output_1 = OUTPUT_DIR / PART_1_NAME
    output_2 = OUTPUT_DIR / PART_2_NAME

    def write_playlist(path: Path, channels):
        content = "#EXTM3U\n\n"

        content += "\n\n".join(channels)

        content += "\n"

        path.write_text(
            content,
            encoding="utf-8",
            newline="\n"
        )

        logger.info(
            "Создан файл: %s | записей: %d | размер: %d байт",
            path,
            len(channels),
            path.stat().st_size
        )

    write_playlist(output_1, part_1)
    write_playlist(output_2, part_2)

    return output_1, output_2


# ============================================================
# MAIN
# ============================================================

def main():
    logger.info("=" * 60)
    logger.info("M3U ULTRA REPAIR & REBUILDER")
    logger.info("=" * 60)

    if not RAW_M3U.strip():
        raise RuntimeError("RAW_M3U пуст. Вставь исходный плейлист.")

    records = rebuild_playlist(RAW_M3U)

    file_1, file_2 = save_two_parts(records)

    logger.info("=" * 60)
    logger.info("ПЕРЕСБОРКА ЗАВЕРШЕНА")
    logger.info("Всего каналов: %d", len(records))
    logger.info("PART 1: %s", file_1)
    logger.info("PART 2: %s", file_2)
    logger.info("Дедупликация: ОТКЛЮЧЕНА")
    logger.info("Проверка потоков: НЕ ВЫПОЛНЯЛАСЬ")
    logger.info("=" * 60)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        logger.exception("Критическая ошибка: %s", error)
        sys.exit(1)
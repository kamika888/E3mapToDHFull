#####################
# Country main data #
#####################

country =
{ tag                    = SPR
  regular_id             = SPA
  ai_settings			 = { flags = { RESInit = 1 WARDebt = 5 ideology = 5 war_preparedness = 4 } }
  intrinsic_gov_type     = left_wing_radical
	manpower               = 30 
	# Resource Reserves 
	energy                 = 2280
	metal                  = 1140
	rare_materials         = 570
	oil                    = 500 
	supplies               = 500 
	money                  = 400 
	dissent                = 30 

	transports             = 100 
	escorts                = 27 
  capital                = 341
  # Gibralter claim
  free = { 
	ic = 2 
	energy = 2
	metal = 1 
	supplies = 1 
	transport = 0.1500 
	manpower = 0.0040 
  } 
  extra_tc = 5 
  SpyInfo                = { country = "SPR" NumberOfSpies = 1 }
  diplomacy =
  { relation = { tag = ENG value = -10 }
    relation = { tag = FIN value = 35 }
    relation = { tag = VIC value = 10 }
    relation = { tag = GER value = -50 }
    relation = { tag = IRE value = 50 }
    relation = { tag = ITA value = -50 }
    relation = { tag = POR value = -50 }
    relation = { tag = SOV value = -10 }
  }

  nationalprovinces      = { 
333 339 338 341 343 346 347 349 350 351 352 353 354 342 340 330 329 357 961 962 963 964 348 2243 1532 1531 1162 1161 1157 1714
1734 1726 2617 2618 3181 3182 3183 3185 3186 3187 3190 3191 3192 3193 3194 3195 3196 3197 3198 3199 3200 3201 3202 3203 3204
3205 954 957 6526 7106 7107 7108 7109 7114 7115 7116 7117 7118 7132 7133 7134 7135 7136 7164 7981 2244 3184
334 3178 7121 1537 3179 7119 7120 #Galician
332 7165 3180 #Leonese
                           }
  claimedprovinces 		 = { 
4410 4414 7895 955 4416 7901 4390 2332 2339 4417 4412 4411 2331 4389 4415 7894 1034 4413 7892 1091 7893 971 6945 972 7896 967 4900
3189 3188 536 7111 537 356 7110 7113 7112 355 2619 535 2620 358 2581 #catalan
331 7127 326 #Basque
#Morocco
956 958 959 960 966 968 969 1121 2900 2901 2902 2903 4391 4392 4393 4394 4395 4396 4397 4398 4399 4400 4401 4402 4403 4404 4405 4406 4407 4408 4409
}
  ownedprovinces         = { 334  332  333  339  338  341  343  346  347  349  350  351  352  353  354  342  355  340  330  331  356  329  357  535 
                             536  537  961  962  963  964    957  955  954  967  971  972  1091
							 2243 2244
							 1537 1532 1531 1162 1161 1157
							 1714 1734 1726
							 1034 2332 2339 
							 2617 2618 2619 2620
							 3178	3179	3180	
3181	3182	3183	3184	3185	3186	3187	3188	3189	3190	
3191	3192	3193	3194	3195	3196	3197	3198	3199	3200	
3201	3202	3203	3204	3205
4389 4390 4410 4411 4412 4413 4414 4415 4416 4417 4900 6526
6945
7106 7107 7108 7109 7110 7111 7112 7113 7114 7115 7116 7117 7118 7119 7120 7121 7127 7132 7133 7134 7135 7136 7164 7165 7981
7892 7893 7894 7895 7896 7901
                           }
  # Spanish Guinea
  controlledprovinces    = { 334  332  333  339  338  341  343  346  347  349  350  351  352  353  354  342  355  340  330  331  356  329  357  535 
                             536  537  961  962  963  964    957  955  954  967  971  972  1091
							 2243 2244
							 1537 1532 1531 1162 1161 1157
							 1714 1734 1726
							 1034 2332 2339 
							 2617 2618 2619 2620
							 3178	3179	3180	
3181	3182	3183	3184	3185	3186	3187	3188	3189	3190	
3191	3192	3193	3194	3195	3196	3197	3198	3199	3200	
3201	3202	3203	3204	3205
4389 4390 4410 4411 4412 4413 4414 4415 4416 4417 4900 6526
6945
7106 7107 7108 7109 7110 7111 7112 7113 7114 7115 7116 7117 7118 7119 7120 7121 7127 7132 7133 7134 7135 7136 7164 7165 7981
7892 7893 7894 7895 7896 7901
                           }
  # Semi-Major Tech '36
  # Group C 1936 techs
  # ######################
   techapps               = { 
#Early Fighter  
4500 4510 4520 4530 4540 4550 4010 4020
#Basic Armoured Car  
2860 2870 2880 2020
#Tankette 
7600 7610 2620 2010 2630 2640
#Early Anti-Tank Artillery 
#2400
#Great War Heavy Field Artillery 
2290 2300 2310 
#Early Static Anti-Air Artillery 
2800 2450 21180 21190
#Early Bomber 
4600 4610 4620 4630 4120 4130
#Basic Anti-Air Artillery Brigade 
2810 2820 2510
#Naval Infantry
#1560 1570 1580
#Interbellum Supply 
1910 1920 1930 1940 1950 1960
#Engineers
1830 1840 1850 1860
#Early Battleship 
3410 3420 3430 3440 3450 3456 3460 3470
#Improved Heavy Cruiser 
3210 3220 3230 3240 3250
#Short Range Submarine 
3610 3620 3630 3640
#Interwar Light Cruiser 
3110 3120 3130 3140
#Improved Destroyer 
3010 3020 3030 3040 3050 3060
#Great War Infantry Division  
1010  1020 1030 1040 1050 1060 
#Great War Cavalry Division  
13060 13070 13080 1310 1320 1330 1340
#Early Mountain Division 
1160  1170 1180 1190 1200 1210 1220 1230 1240
#Modern Agriculture  
5700 5710 5010
#Computers & cryptografi
5310 54010 54020 54030 5316 5326
#Manufactoring
5810 5820 5050 5830
#Improved Construction Engineering 
5800 5080 5090 
#Basic Oil Refining 
##5190 
#Multirole fighter
4300 4310 4320 4330
#ww1 strategic bomber
4800 4810 4820
#ww1 navalbomber
4700 4710
#Torpedo & ASW 18
3720 3730 3736 3740 3750 3900
#Troopships
3810
#Medicine
5600 5610 5620 
#Improved Great War Hospital System
14000 14010

# WWI Land Doctrines - Entente line: eng fra ita usa bel hol jap
6500 6510 6530 6580 6600 6610 6680 6620 6630 6640 6650 6660 6670 6540 6910
#Landdoctrine ww2 - firepower focus
6010 6020

#Naval Doctrines
8010 8020 8040 8050 
#Air Doctrines - ww2 techs
27480 27490 27500 27510 27520 27530 27540 27550 27570 27580 27590 27600 9030 9020 27560 27460 27470 9010
} 
  policy =
  { date              = { year = 0 month = january day = 0 }
     democratic        = 1 
     political_left    = 5 
     freedom           = 6 
     free_market       = 4
     professional_army = 3 
     defense_lobby     = 2 
     interventionism   = 3 
  }
inventions = { 3000027 }
   headofstate            = {  type = 9 id = 255001  } 
   headofgovernment       = {  type = 9 id = 255002  } 
   foreignminister        = {  type = 9 id = 255003  } 
   armamentminister       = {  type = 9 id = 255004  } 
   ministerofsecurity     = {  type = 9 id = 255005  } 
   ministerofintelligence = {  type = 9 id = 255006  } 
   chiefofstaff           = {  type = 9 id = 255007  } 
   chiefofarmy            = {  type = 9 id = 255008  } 
   chiefofnavy            = {  type = 9 id = 255009  } 
   chiefofair             = {  type = 9 id = 255010  } 
   dormant_leaders        = {
     255008 255051
     256001 256002 256003 256004 256005 256006 256007 256008 256009 256010 256011 256012 256013 256014 256015 256016 256017 256018 256019 256020 256021 256022 256023 256024 256025 256026 256027 256028 256029 256030 256031 256032 256033 256034 256035 256036 256037 256038 256039 256040 256041 256042 256043 256044 256045 256046 256047 256048 256049 256050 256051 256052 256053 256054 256055 256056 256057 256058 256059 256060 256061 256062 256063 256064 256065 256066 256067 256068 256069 256070 256071 256072 256073 256074 256075 256076 256077 256078 256079 256080 256081 256082 256083 256084 256085 256086 256087 256088 256089 256090 256091 256092 256093 256094 256095 256096 256097 256098 256099 256100 256101 256102 256103 256104 256105 256106 256107 256108 256109 256110 256111 256112 256113 256114 256115 256116 256117 256118 256119 256120 256121 256122 256123 256124 256125 256126 256127 256128 256129 256130 256131 256132 256133 256134 256135 256136 256137 256138 256139 256140 256141 256142 256143 256144 256145 256146 256147 256148 256149 256150 256151 256152 256153 256154 256155 256156 256157 256158 256159 256160 256161 256162 256163 256164 256165 256166 256167 256168 256169 256170 256171
     256172 256173 256174 256175 256176 256177 256178 256179 256180 256181 256182 256183 256184 256185 256186 256187 256188 256189 256190 256191 256192 256193 256194 256195 256196 256197 256198 256199 256200 256201 256202 256203 256204 256205 256206 256207 256208 256209 256210 256211 256212 256213 256214 256215 256216 256217 256218 256219 256220 256221 256222 256223 256224 256225 256226 256227 256228 256229 256230 256231 256232 256233 256234 256235 256236 256237 256238 256239 256240 256241 256242 256243 256244 256245 256246 256247 256248 256249 256250 256251 256252 256253 256254 256255 256256 256257 256258 256259 256260 256261 256262 256263 256264 256265 256266 256267 256268 256269 256270 256271 256272 256273 256274 256275 256276 256277 256278 256279 256280 256281 256282 256283 256284 256285 256286 256287 256288 256289 256290 256291 256292 256293 256294 256295 256296 256297 256298 256299 256300 256301 256302 256303 256304 256305 256306 256307 256308 256309 256310 256311 256312 256313 256314 256315 256316 256317 256318 256319 256320 256321 256322
     256323 256324 256325 256326 256327 256328 256329 256330 256331 256332 256333 256334 256335 256336 256337 256338 256339 256340 256341 256342 256343 256344 256345 256346 256347 256348 256349 256350 256351 256352 256353 256354 256355 256356 256357
     256358 256359 256360 256361 256362 256363 256364 256365 256366 256367 256368 256369 256370 256371 256372 256373 256374 256375 256376 256377 256378 256379 256380 256381 256382 256383 256384 256385 256386 256387 256388 256389 256390 256391 256392 256393 256394 256395 256396 256397 256398 256399 256400 256401 256402 256403 256404 256405 256406 256407 256408 256409 256410 256411 256412 256413 256414 256415 256416 256417 256418 256419 256420 256421 256422 256423 256424 256425 256426 256427 256428 256429 256430 256431
   }
  # Spanish Troops
   landunit = 
   {  id       = {  type = 27600 id = 1  } 
     location = 341 
     name     = "1a División Orgánica" 
     Division = 
     {  id   = {  type = 27600 id = 2  } 
       name = "1a División Orgánica" # HQ in Madrid
       type = infantry 
	   model      = 7
       extra = light_armor_brigade
	   brigade_model = 2
	   strength = 75
      } 
    } 
   landunit = 
   {  id       = {  type = 27600 id = 3  } 
     location = 341 
     name     = "1a División de Caballería" 
     Division = 
     {  id   = {  type = 27600 id = 4  } 
       name = "1a División de Caballería" # HQ in Madrid
       type = cavalry 
	   model      = 8
       extra = artillery 
	   brigade_model = 1
	   strength = 75
      } 
     Division = 
     {  id       = {  type = 27600 id = 5  } 
       name     = "Brigada Blindada" # HQ in Madrid
       type     = infantry 
       model    = 0
       strength = 75 
	   extra = medium_armor
	   brigade_model = 1
      } 
    } 
   landunit = 
   {  id       = {  type = 27600 id = 6  } 
     location = 347 
     name     = "2a División Orgánica" 
     Division = 
     {  id    = {  type = 27600 id = 7  } 
       name  = "2a División Orgánica" # HQ in Sevilla
       type  = infantry 
	   model      = 7
       extra = artillery 
	   brigade_model = 6
	strength = 75
      } 
    } 
   landunit = 
   {  id       = {  type = 27600 id = 8  } 
     location = 354 
     name     = "3a División Orgánica" 
     Division = 
     {  id    = {  type = 27600 id = 9  } 
       name  = "3a División Orgánica" # HQ in Valencia
       type  = infantry 
	   model      = 7
       extra = cavalry_brigade
	   brigade_model = 8
	strength = 75
      } 
    } 
   landunit = 
   {  id       = {  type = 27600 id = 10  } 
     location = 357 
     name     = "4a División Orgánica" 
     Division = 
     {  id   = {  type = 27600 id = 11  } 
       name = "4a División Orgánica" # HQ in Barcelona
       type = infantry 
	   model      = 7
       extra = artillery
	   brigade_model = 1
	strength = 75
      } 
    } 
   landunit = 
   {  id       = {  type = 27600 id = 12  } 
     location = 330 
     name     = "5a División Orgánica" 
     Division = 
     {  id   = {  type = 27600 id = 13  } 
       name = "5a División Orgánica" # HQ in Zaragoza
       type = infantry 
	   model      = 7
       extra = cavalry_brigade
	   brigade_model = 8
	strength = 75
      } 
    } 
   landunit = 
   {  id       = {  type = 27600 id = 14  } 
     location = 2244 
     name     = "Brigadas de Montaña" 
     Division = 
     {  id   = {  type = 27600 id = 15  } 
       name = "Brigadas de Montaña" 
       type = bergsjaeger 
	   model      = 7
	strength = 60
      } 
    } 
   landunit = 
   {  id       = {  type = 27600 id = 16  } 
     location = 333 
     name     = "6a División Orgánica" 
     Division = 
     {  id    = {  type = 27600 id = 17  } 
       name  = "6a División Orgánica" # HQ in Burgos
       type  = infantry 
	   model      = 7
       extra = anti_air 
	   brigade_model = 0
	strength = 75
      } 
    } 
   landunit = 
   {  id       = {  type = 27600 id = 18  } 
     location = 1532 
     name     = "7a División Orgánica" 
     Division = 
     {  id   = {  type = 27600 id = 19  } 
       name = "7a División Orgánica" # HQ in Valladolid
       type  = infantry 
	   model      = 7
       extra = artillery
	   brigade_model = 1
	strength = 75
      } 
    } 
   landunit = 
   {  id       = {  type = 27600 id = 20  } 
     location = 334 
     name     = "8a División Orgánica" 
     Division = 
     {  id    = {  type = 27600 id = 21  } 
       name  = "8a División Orgánica" # HQ in La Coruña
       type  = infantry 
	   model      = 7
       extra = artillery
	   brigade_model = 1
	strength = 75
      } 
    } 
   landunit = 
   {  id       = {  type = 27600 id = 22  } 
     location = 535 
     name     = "Comandancia Militar de Baleares" 
     Division = 
     {  id       = {  type = 27600 id = 23  } 
       name     = "Comandancia Militar de Baleares" 
       type     = infantry 
	   model      = 6
       strength = 30 
      } 
    } 
   landunit = 
   {  id       = {  type = 27600 id = 24  } 
     location = 963 
     name     = "Comandancia Militar de Canarias" 
     Division = 
     {  id       = {  type = 27600 id = 25  } 
       name     = "Comandancia Militar de Canarias" 
       type     = infantry 
	   model      = 6
       strength = 30 
      } 
    } 
   landunit = 
   {  id       = {  type = 27600 id = 26  } 
     location = 332 
     name     = "Comandancia Militar de Asturias" # created after the Asturias Insurrection of 1934
     Division = 
     {  id       = {  type = 27600 id = 27  } 
       name     = "Comandancia Militar de Asturias" 
       type     = infantry 
	   model      = 6
       strength = 30 
      } 
    } 
   landunit = 
   {  id       = {  type = 27600 id = 28  } 
     location = 971 
     name     = "Fuerzas de África Occidental" 
     Division = 
     {  id       = {  type = 27600 id = 29  } 
       name = "Fuerzas de África Occidental" 
       type = militia
	   model      = 3
	strength = 10
      } 
    } 
   landunit = 
   {  id       = {  type = 27600 id = 30  } 
     location = 957 
     name     = "Circunscripción Occidental" 
     Division = 
     {  id       = {  type = 27600 id = 31  } 
       name     = "Tercios de la Legión" 
       type     = infantry 
	   model      = 7
       strength = 60 
      } 
     Division = 
     {  id       = {  type = 27600 id = 32  } 
       name     = "Mehal-La 1" 
       type     = militia
	   model      = 2
       strength = 50 
      } 
     Division = 
     {  id       = {  type = 27600 id = 33  } 
       name     = "Mehal-La 3" 
       type     = militia
	   model      = 2
       strength = 50 
      } 
     Division = 
     {  id       = {  type = 27600 id = 34  } 
       name     = "Mehal-La 4" 
       type     = militia
	   model      = 2
       strength = 50 
      } 
    } 
   landunit = 
   {  id       = {  type = 27600 id = 35  } 
     location = 2332 
     name     = "Circunscripción Oriental" 
     Division = 
     {  id       = {  type = 27600 id = 36  } 
       name     = "Fuerzas Regulares Indigenas" 
       type     = infantry
	   model      = 5
       strength = 70 
      } 
     Division = 
     {  id       = {  type = 27600 id = 37  } 
       name     = "Mehal-La 2" 
       type     = militia
	   model      = 2
       strength = 50 
      } 
     Division = 
     {  id       = {  type = 27600 id = 38  } 
       name     = "Mehal-La 5" 
       type     = militia
	   model      = 2
       strength = 50 
      } 
    } 
   landunit = 
   {  id       = {  type = 27600 id = 39  } 
     location = 1091 
     name     = "Guardias Coloniales" 
     Division = 
     {  id       = {  type = 27600 id = 40  } 
       name     = "Guardias Coloniales" 
       type     = militia 
	   model      = 4
       strength = 30 
      } 
    } 
   # Some naval units were clearly outdated or in bad fighting shape. Strength has been reduced in those cases. 
	navalunit = { 
		id = { type = 27600 id = 50 } 
		name = "Base Naval Cádiz" 
		location = 356 
		base = 356 
		division = { 
			id = { type = 27600 id = 51 } 
			name = "ARE República" 
			type = light_cruiser 
			model = 3 
			strength = 60 
			} 
		division = { 
			id = { type = 27600 id = 52 } 
			name = "Flotilla de Destructores No. 3" 
			type = destroyer 
			model = 4
			} 
		} 
	navalunit = { 
		id = { type = 27600 id = 53 } 
		name = "ARE Méndez Núñez" 
		location = 356 
		base = 356 
		division = { 
			id = { type = 27600 id = 54 } 
			name = "ARE Méndez Núñez" 
			type = light_cruiser 
			model = 3 
			} 
		} 
	navalunit = { 
		id = { type = 27600 id = 55 } 
		name = "Escuadrón de Batalla" 
		location = 356 
		base = 356 
		division = { 
			id = { type = 27600 id = 56 } 
			name = "1a Flotilla de Transporte Naval" 
			type = transport model = 1 
			} 
		division = { 
			id = { type = 27600 id = 57 } 
			name = "2a Flotilla de Transporte Naval" 
			type = transport model = 1 
			} 
		division = { 
			id = { type = 27600 id = 58 } 
			name = "Flotilla de Torpederas No. 1" 
			type = destroyer 
			model = 0
			} 
		division = { 
			id = { type = 27600 id = 59 } 
			name = "Flotilla de Torpederas No. 2" 
			type = destroyer 
			model = 0
			} 
		} 
	navalunit = { 
		id = { type = 27600 id = 60 } 
		name = "Armada Colonial" 
		location = 356 
		base = 356 
		division = { 
			id = { type = 27600 id = 61 } 
			name = "Flotilla de Destructores No. 1" 
			type = destroyer 
			model = 3
			} 
		division = { 
			id = { type = 27600 id = 62 } 
			name = "3a Flotilla de Transporte Naval" 
			type = transport model = 1 
			} 
		division = { 
		 id = { type = 27600 id = 63 } 
		 name = "4a Flotilla de Transporte Naval" 
		 type = transport model = 1 
		 } 
		division = { 
			id = { type = 27600 id = 64 } 
			name = "Flotilla de Destructores No. 2" 
			type = destroyer 
			model = 4
			} 
		} 
	navalunit = { 
		id = { type = 27600 id = 65 } 
		name = "Grupo C" 
		location = 356 
		base = 356 
		division = { 
			id = { type = 27600 id = 66 } 
			name = "S101 Flotilla" 
			type = submarine 
			model = 2 
			} 
		division = { 
			id = { type = 27600 id = 67 } 
			name = "S103 Flotilla" 
			type = submarine 
			model = 3 
			} 
		}     
	navalunit = { 
		id = { type = 27600 id = 68 } 
		name = "I Flotilla de la Armada" 
		location = 356 
		base = 356 
		division = { 
			id = { type = 27600 id = 69 } 
			name = "ARE Jaime I" 
			type = battleship 
			model = 2 
			strength = 50 
			} 
		division = { 
			id = { type = 27600 id = 70 } 
			name = "ARE España" 
			type = battleship 
			model = 2 
			} 
		division = { 
			id = { type = 27600 id = 71 } 
			name = "ARE Almirante Cervera" 
			type = light_cruiser 
			model = 3 
			} 
		division = { 
			id = { type = 27600 id = 72 } 
			name = "ARE Libertad" 
			type = light_cruiser 
			model = 3 
			} 
		division = { 
			id = { type = 27600 id = 73 } 
			name = "ARE Miguel de Cervantes" 
			type = light_cruiser 
			model = 3 
			} 
		division = { 
			id = { type = 27600 id = 74 } 
			name = "Flotilla de Destructores No. 4" 
			type = destroyer 
			model = 4
			} 
		} 
   airunit = 
   {  location = 341 
     base     = 341 
     id       = {  type = 27600 id = 100  } 
     name     = "1a Escuadra Aérea" 
     Division = 
     {  id       = {  type = 27600 id = 101  } 
       name     = "1er Grupo Táctico" 
       strength = 30 
       type     = tactical_bomber
		model    = 4  
      } 
    } 
   airunit = 
   {  location = 356 
     base     = 356 
     id       = {  type = 27600 id = 103  } 
     name     = "2a Escuadra Aérea" 
     Division = 
     {  id       = {  type = 27600 id = 104  } 
       name     = "1er Grupo de Caza" 
       strength = 30 
       type     = interceptor 
	   model    = 6
      } 
    }  
   airunit = 
   {  location = 963 
     base     = 963 
     id       = {  type = 27600 id = 106  } 
     name     = "Fuerzas Aéreas del África" 
     Division = 
     {  id       = {  type = 27600 id = 107  } 
       name     = "1er Grupo de Bombardeo" 
       strength = 30 
       type     = tactical_bomber 
	   model    = 4
      } 
     Division = 
     {  id       = {  type = 27600 id = 108  } 
       name     = "2o Grupo de Caza" 
       strength = 30 
       type     = interceptor 
	   model    = 5
      } 
    } 
   division_development = 
   {  name  = "ARE Canarias" 
     type  = heavy_cruiser 
     model = 4 
     new_model = no
     cost  = 0.3 
     id    = {  type = 27600 id = 500  } 
     date  = {  year = 1936 month = march day = 1  } 
    } 
   division_development = 
   {  name  = "ARE Baleares" 
     type  = heavy_cruiser 
     model = 4 
     new_model = no
     cost  = 0.3 
     id    = {  type = 27600 id = 501  } 
     date  = {  year = 1936 month = june day = 1  } 
    } 
	division_development = {
		name = "S104 Flotilla"
		type = submarine
		model = 3
		cost = 0.1
		id = { type = 27600 id = 502 }
		date = { year = 1936 month = march day = 1 }
	}

	#asturias forces initial
	landdivision = { dormant = yes id = { type = 27600 id = 600 }  name = "63a División de Infantería"  					type = infantry		model = 9 	strength = 70							} 
	landdivision = { dormant = yes id = { type = 27600 id = 601 }  name = "Agrupación Líster (PCE-JSU)"						type = militia		model = 5 	strength = 50							} 
	
	landdivision = { dormant = yes id = { type = 27600 id = 602 }  name = "Col. Solidaridad Obrera (CNT-FAI)"				type = militia		model = 5 	strength = 50							} 
	landdivision = { dormant = yes id = { type = 27600 id = 603 }  name = "Columna Ramos (CNT-FAI)"							type = militia		model = 5 	strength = 50							} 
	
	#asturias forces after evacuation
	landdivision = { dormant = yes id = { type = 27600 id = 610 }  name = "63a División de Infantería"  					type = infantry		model = 9 	strength = 50	experience = 90			} 
	landdivision = { dormant = yes id = { type = 27600 id = 611 }  name = "Agrupación Líster (PCE-JSU)"						type = militia		model = 5 	strength = 50	experience = 90			} 
	
	landdivision = { dormant = yes id = { type = 27600 id = 612 }  name = "Col. Solidaridad Obrera (CNT-FAI)"				type = militia		model = 5 	strength = 50	experience = 90			} 
	landdivision = { dormant = yes id = { type = 27600 id = 613 }  name = "Columna Ramos (CNT-FAI)"							type = militia		model = 5 	strength = 50	experience = 90			} 
	
	#remaining basque troops
	landdivision = { dormant = yes id = { type = 27600 id = 620 }  name = "Agrupación Pasionaria (PCE-JSU)"					type = militia		model = 5 	strength = 50	experience = 90			} 
	landdivision = { dormant = yes id = { type = 27600 id = 621 }  name = "Agrupación Thaelmann (PCE-JSU)"					type = militia		model = 5 	strength = 50	experience = 90			} 
	
	landdivision = { dormant = yes id = { type = 27600 id = 630 }  name = "Regimiento Wad-Ras núm. 1"	locked = yes		type = garrison		model = 4 	strength = 50	experience = 10 		} 
	
	landdivision = { dormant = yes id = { type = 27600 id = 640 }  name = "9a División de Infantería"						type = infantry		model = 9 	strength = 70	experience = 60	extra = artillery	brigade_model = 7	locked = yes	} 
	landdivision = { dormant = yes id = { type = 27600 id = 641 }  name = "Agrupación 1 de Mayo (UGT-PSOE)"					type = militia		model = 5 	strength = 50	experience = 60											locked = yes	} 
	landdivision = { dormant = yes id = { type = 27600 id = 642 }  name = "Batallones de voluntarios de Toledo"				type = garrison		model = 5 	strength = 50	experience = 60											locked = yes	}
  }


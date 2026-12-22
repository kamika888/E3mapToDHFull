#####################
# Country main data #
#####################

country =
{ tag                    = SPA
  regular_id             = SPR
  puppet				 = SPR
  ai_settings			 = { flags = { WARDebt = 5 MOB_level = 3 ideology = 3 war_preparedness = 4 ShadowState = 1 } }
  intrinsic_gov_type     = fascist
	manpower               = 3 
	# Resource Reserves 
	energy                 = 10
	metal                  = 10
	rare_materials         = 10
	oil                    = 10 
	supplies               = 10 
	money                  = 50 
	dissent                = 0 

	transports             = 0 
	escorts                = 0 
    capital                = 8003
	
	  free = {
		ic = -3
	  }

  SpyInfo                = { country = "SPA" NumberOfSpies = 1 }
  diplomacy =
  { relation = { tag = ENG value = -10 }
    relation = { tag = FIN value = 35 }
    relation = { tag = VIC value = -10 }
    relation = { tag = GER value = 50 }
    relation = { tag = IRE value = 50 }
    relation = { tag = ITA value = 50 }
    relation = { tag = POR value = 50 access = yes }
    relation = { tag = SOV value = -50 }
  }

  nationalprovinces      = { 
333 339 338 341 343 346 347 349 350 351 352 353 354 342 340 330 329 357 961 962 963 964 348 2243 1532 1531 1162 1161 1157 1714
1734 1726 2617 2618 3181 3182 3183 3185 3186 3187 3190 3191 3192 3193 3194 3195 3196 3197 3198 3199 3200 3201 3202 3203 3204
3205 954 957 6526 7106 7107 7108 7109 7114 7115 7116 7117 7118 7132 7133 7134 7135 7136 7164 7981 2244 3184
334 3178 7121 1537 3179 7119 7120 #Galician
332 7165 3180 #Leonese
8003
                           }
  claimedprovinces 		 = { 
4410 4414 7895 955 4416 7901 4390 2332 2339 4417 4412 4411 2331 4389 4415 7894 1034 4413 7892 1091 7893 971 6945 972 7896 967 4900
3189 3188 536 7111 537 356 7110 7113 7112 355 2619 535 2620 358 2581 #catalan
331 7127 326 #Basque
#Morocco
956 958 959 960 966 968 969 1121 2900 2901 2902 2903 4391 4392 4393 4394 4395 4396 4397 4398 4399 4400 4401 4402 4403 4404 4405 4406 4407 4408 4409
}
  ownedprovinces         = { 
8003
                           }
  # Spanish Guinea
  controlledprovinces    = { 
8003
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
     political_left    = 3 
     freedom           = 6 
     free_market       = 4
     professional_army = 3 
     defense_lobby     = 2 
     interventionism   = 4 
  }
inventions = { 3000027 }
headofstate            = { type = 9 id = 35400  } 
headofgovernment       = { type = 9 id = 35401  } 
foreignminister        = { type = 9 id = 35402  } 
armamentminister       = { type = 9 id = 35403  } 
ministerofsecurity     = { type = 9 id = 35404  } 
ministerofintelligence = { type = 9 id = 35405  } 
chiefofstaff           = { type = 9 id = 35406  } 
chiefofarmy            = { type = 9 id = 35407  } 
chiefofnavy            = { type = 9 id = 35408  } 
chiefofair             = { type = 9 id = 35409  } 

	landdivision = { dormant = yes id = { type = 27600 id = 700 }  name = "51a División de Infantería"				type = infantry		model = 9 	strength = 70	experience = 60	extra = artillery	brigade_model = 7	locked = yes	} 
	landdivision = { dormant = yes id = { type = 27600 id = 701 }  name = "52a División de Infantería"				type = infantry		model = 9 	strength = 50	experience = 60	extra = artillery	brigade_model = 7	locked = yes	} 
	landdivision = { dormant = yes id = { type = 27600 id = 702 }  name = "Bandera de Toledo (FE-JONS)"       type = militia		model = 5 	strength = 50	experience = 60												              locked = yes	} 
	landdivision = { dormant = yes id = { type = 27600 id = 703 }  name = "Regimiento Aragón núm. 17"         type = garrison		model = 5 	strength = 50	experience = 60												              locked = yes	} 

}


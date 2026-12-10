#####################
# Country main data #
#####################

country =
{ tag                    = AUS
  ai_settings			 = { flags = { RESInit = 1 ideology = 2 } }
  regular_id             = GER
  capital                = 463
	manpower               = 63 
	# Resource Reserves 
	energy                 = 1140
	metal                  = 570
	rare_materials         = 285
	oil                    = 500 
	supplies               = 500 
	money                  = 10 
  free = { 
	ic = 2 
	energy = 2
	metal = 1 
	supplies = 1 
	transport = 0.1500 
	manpower = 0.0040 
  } 
  extra_tc = 5 
  SpyInfo                = { country = "AUS" NumberOfSpies = 1 }
  diplomacy =
  { relation = { tag = ENG value = 75 }
    relation = { tag = FIN value = 55 }
    relation = { tag = VIC value = -10 }
    relation = { tag = GER value = 100 }
    relation =
    { tag        = HUN
      value      = 100
    }
    relation = { tag = IRE value = 10 }
    relation = { tag = ITA value = 125 }
    relation = { tag = SCH value = 50 }
  }
  
  nationalprovinces      = { 
							 307 208 3264 483 #Poland
							 456 3363 494 3370 495 430 3382 197 205 3715 1839 3717 3463 #Foreign germans
							 66  67  74  75  76  80  81  82  83  84  85  86  87  88  
							 89  90  296 297 298 299 300 301 302 304 308 309 310 311 312 313
                             314 315 374 375 376 473 482 510 73 71 72 316 
							 223 1779 1810 1811 1400 1623 1595
							 1405 546 547 1014 970 989 1018 1016 1015
							 303 2606 533 532 486 2381 2292 2597 1904 2370
							 2627 2647
							 3238	3239	3240	3241	3242	3243	3244	3245	3246	
							 3247	3248	3249	3250	3251	3252	3253	3254	3255	
							 3256	3257	3258	3259	3260	3261
							 3216 3214 3215 2273 373 377 1408 462 461 3217 460 2329 463 2328 2327 465 464 467 53 466 3262 471 472 3376 3375
							 6500 6519 6520 6521 6518
							 6917
							 7045 7046 7047 7177 7178 7179 7180 7181 7182 7183 7184 7185 7186 7187 7188 7189 7190 7260 7266 7986
							 7040 459
                           }
  claimedprovinces = { 91 371 470 3228 469 1888 468 3229 475 474 3263 483 3264 208 307 3265 306 6560 2628 2296 7122 
	193 194 195 196 199 1886 3286 3394 #Estonia
	205 204 203 197 202 198 3283 3284 3285 #Latvia
	380 7124 666 2326 1082 2289
	#70
  }
  ownedprovinces         = { 373 377 460 461 462 463 464 465 2327 2328 2329 3217 3375 3376 7040 }
  controlledprovinces    = { 373 377 460 461 462 463 464 465 2327 2328 2329 3217 3375 3376 7040 }

  # Western Minor Tech '36
  # Group C 1936 techs
  # ######################
   techapps               = { 
#Basic Armoured Car  
2860 2870 2880 2020 2150
#Early Tank 
7600 7610 2620 2010 2630 2640 2646 2650 
#Great War Heavy Field Artillery 
2290 2300 2310 2900
#Early Static Anti-Air Artillery 
2800 2450 21180 21190
#Basic Anti-Air Artillery Brigade 
2810 2820 2510
#Early Anti-Tank Artillery 
##2400
#Early Infantry Division  
1010  1020 1030 1040 1050 1060 1070 1080 1090
#1930 Cavalry Division  
13060 13070 13080 1310 1320 1330 1340 1350 1360 1370
#Early Mountain Division 
1160  1170 1180 1190 1200 1210 1220 1230 1240
#Motorised Inf
1396
#Naval Infantry
1560
#Engineers
1830 1840 1850 1860
#Interbellum 1930 Supply 
1910 1920 1930 1940 1950 1960 1970 1980
#Modern Agriculture 
5700 5710 5010
#Basic Machine Tools 
5810 5820 5050 5830 5060
#Improved Construction Engineering 
5800 5080 5090 
#improved Oil Refining #5190

#Computers 
5310 54010 54020 54030
#cryptografi
5316 5326
#Faculty of Atomic Research 
5470 5480
#Medicine
5600 5610 5620 5630
#Exp. Rocket
5560

#Improved Destroyer 
3010 3020 3030 3040 3050 3060 
#Basic Light Cruiser 
3110 3120 3130 3140 3150 3160
#Improved Heavy Cruiser 
3210 3220 3230 3240 3250 3260 
#Early Battleship 
3410 3420 3430 3440 3450 3456 3460 3470
#Great War Air Carrier 
3510
#Improved Light carrier 
12100 12110 12120
#Short Range Submarine 
3610 3620 3630 3640
# Battle Cruiser
3310 3320 3330 3340
#Torpedo & ASW 18
3720 3730 3736 3740 3750 3900
#Troopships
3810 3820

#Early Fighter  
4500 4510 4520 4530 4540 4550 4010 4020
#Early Bomber 
4600 4610 4620 4630 4120 4130
#Multirole fighter
4300 4310 4320 4330
#SEAPLANES
4740 4750 4760 4770
#ww1 strategic bomber
4800 4810 4820
#ww1 navalbomber
4700 4710
#CAG 30
4900 4910
#Great War Hospital System 
14000 14010 14020

# Great War Land Doctrines (entente)
6500 6510 6530 6580 6600 6610 6680 6620 6630 6640 6650 6660 6670 6540 6910
#Land Doctrines
6560 6030

#Naval Doctrines
# Theories
8010 8020 8030 8040 8050 8060 8070 8080 
# Amphibious Warfare
82300
# Naval Logistics
82500
# Naval Interdiction
8500 8510 8550 8600 
# Engagement Tactic (Fleet-in-Being)
8900 8910 8920 8930 8940
# Naval Supremacy
8100 8110 8120 8150 8160 8200 8210

#Air Doctrines - ww2 techs
27480 27490 27500 27510 27520 27530 27540 27550 27570 27580 27590 27600 9030 9020 27560 27460 27470 9010 9040

} 
 inventions = { 3000027 }
  policy =
  { date              = { year = 0 month = january day = 0 }
     democratic        = 1 
     political_left    = 2
     free_market       = 3
     freedom           = 7 
     professional_army = 1 #selective conscription reinstated in july 1936
     defense_lobby     = 3 
     interventionism   = 5
  }
   headofstate            = {  type = 9 id = 115001  } 
   headofgovernment       = {  type = 9 id = 115002  } 
   foreignminister        = {  type = 9 id = 115003  } 
   armamentminister       = {  type = 9 id = 115004  } 
   ministerofsecurity     = {  type = 9 id = 115005  } 
   ministerofintelligence = {  type = 9 id = 115006  } 
   chiefofstaff           = {  type = 9 id = 115007  } 
   chiefofarmy            = {  type = 9 id = 115008  } 
   chiefofnavy            = {  type = 9 id = 115009  } 
   chiefofair             = {  type = 9 id = 115010  } 
   
   
   landunit = 
   {  id       = {  type = 14000 id = 9000  } 
     location = 463 
     name     = "Oberkommando des Bundesheeres" 
     Division = { 
      id = { type = 14000 id = 1706 } 
      name = "Generalstab des Bundesheeres"  
      type = hq         model = 1 strength = 80
     }
     Division = 
     {  id       = {  type = 14000 id = 9001  } 
       name     = "Schnelle Division" 
       type     = cavalry 
       model    = 7 
       strength = 50 
	extra = armored_car
	brigade_model = 2
      } 
     Division = 
     {  id       = {  type = 14000 id = 9002  } 
       name     = "1. 'Burgenland' Division" 
       type     = infantry 
       model    = 7 
       strength = 35
       extra    = artillery 
	   brigade_model = 6
      } 
     Division = 
     {  id       = {  type = 14000 id = 9003  } 
       name     = "2. 'Wien' Division" 
       type     = infantry 
       strength = 30 
       model    = 7
      } 
    } 
   landunit = 
   {  id       = {  type = 14000 id = 9004  } 
     location = 2328 
     name     = "3. 'Niederösterreich' Division" 
     Division = 
     {  id       = {  type = 14000 id = 9005  } 
       name     = "3. 'Niederösterreich' Division" 
       type     = infantry 
	   strength = 30 
       model    = 6 
      } 
    } 
   landunit = 
   {  id       = {  type = 14000 id = 9006  } 
     location = 2327 
     name     = "4. 'Oberösterreich' Division" 
     Division = 
     {  id       = {  type = 14000 id = 9007  } 
       name     = "4. 'Oberösterreich' Division"
       type     = infantry
       strength = 30
       model    = 7
      } 
    } 
   landunit = 
   {  id       = {  type = 14000 id = 9008  } 
     location = 3217 
     name     = "5. 'Steiermark' Division" 
     Division = 
     {  id       = {  type = 14000 id = 9009  } 
       name     = "5. 'Steiermark' Division" 
       type     = bergsjaeger 
       strength = 40 
       model    = 7 
	extra = anti_air
	brigade_model = 1
      } 
    } 
   landunit = 
   {  id       = {  type = 14000 id = 9010  } 
     location = 377 
     name     = "6. 'Salzburg, Nordtirol und Vorarlberg' Division" 
     Division = 
     {  id       = {  type = 14000 id = 9011  } 
       name     = "6. 'Salzburg' Division" 
       type     = bergsjaeger
       strength = 25 
       model    = 7 
      } 
    } 
   landunit = 
   {  id       = {  type = 14000 id = 9012  } 
     location = 461 
     name     = "7. 'Kärnten und Osttirol' Division" 
     Division = 
     {  id       = {  type = 14000 id = 9013  } 
       name     = "7. 'Kärnten' Division" 
       type     = bergsjaeger 
       strength = 25 
       model    = 7 
      } 
    } 

	airunit = { 
	location = 463 #Wien 
	id = { type = 14000 id = 9014 } 
	name = "I./Fliegerregiment Nr. 1"
	base = 463
		division = { id = { type = 14000 id = 9015 } name = "1./ 2. Bomberstaffel"   type = tactical_bomber model = 4 strength = 30 }
	}
	
	airunit = { 
	location = 463 #Wien 
	id = { type = 14000 id = 9016 } 
	name = "II./Fliegerregiment Nr. 1"
	base = 463	
		division = { id = { type = 14000 id = 9017 } name = "1./2./3. Jagdstaffel"   type = interceptor model = 7 strength = 30 }
	}
	
	airunit = { 
	location = 463 #Wien 
	id = { type = 14000 id = 9018 } 
	name = "Fliegerregiment Nr. 2"
	base = 463	
		division = { id = { type = 14000 id = 9019 } name = "4./5./6. Jagdstaffel"   type = interceptor model = 7 strength = 30 }
	}
  } 
 
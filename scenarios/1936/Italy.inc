#####################
# Country main data #
#####################

country =
{ tag                    = ITA
	#Italy just barely misses normal requirements to stay mobilized after the end of Ethiopia (MIL5 instead of MIL6), so using do_not_demob flag.
	ai_settings			 = { flags = { RESInit = 1 WARDebt = 9 Sanctions = 1 SanctionsEvt = 1 ideology = 2 war_preparedness = 5 do_not_demob = 1 ETH_dissent = 1 } }
	manpower               = 714 #was 460
	# Resource Reserves
	energy                 = 26000 
	metal                  = 18000 
	rare_materials         = 8000 
	oil                    = 10000 
	supplies               = 46000 #Italy is at partial mob
	money                  = 500
	belligerence           = 0
	capital                = 515
	transports             = 700
	escorts                = 100
	#SanctionsEvt, will be lifted when Italy defeats Ethiopia
	ic_modifier            = 0.92
  # Illyrian Coast
  free = { 
	ic = 2 
	energy = 2
	metal = 1 
	supplies = 1 
	transport = 0.1500 
	manpower = 0.0040 
  } 
  extra_tc = 5 
  SpyInfo                = { country = "ITA" NumberOfSpies = 6 }
  diplomacy =
  { relation = { tag = AFG value = 50 }
    relation =
    { tag        = ALB
      value      = 10
    }
    relation = { tag = ARG value = 30 }
    relation = { tag = AST value = 1 }
    relation =
    { tag        = AUS
      value      = 125
    }
	relation = { tag = U38 value = 120 access = yes  }  
	relation = { tag = U56 value = 120 access = yes  }  
    relation = { tag = BEL value = -5 }
    relation = { tag = BHU value = 1 }
    relation = { tag = BUL value = 150 }
    relation = { tag = CAN value = 1 }
    relation = { tag = CHL value = 30 }
    relation = { tag = CZE value = 15 }
    relation = { tag = ENG value = -50 }
    relation = { tag = ETH value = -200 }
    relation = { tag = FIN value = 50 }
    relation = { tag = VIC value = -50 }
    relation = { tag = GER value = 50 }
    relation =
    { tag        = GRE
      value      = -35
    }
    relation = { tag = HOL value = -20 }
    relation =
    { tag        = HUN
      value      = 125
    }
    relation = { tag = IRE value = 20 }
    relation = { tag = IRQ value = 25 }
    relation = { tag = NEP value = 1 }
    relation = { tag = NZL value = 1 }
    relation = { tag = OMN value = 50 }
    relation = { tag = POR value = 65 }
    relation =
    { tag        = ROM
      value      = 50
    }
    relation = { tag = SAF value = 1 }
    relation = { tag = SAU value = -25 }
    relation =
    { tag        = SCH
      value      = 1
    }
    relation = { tag = SPR value = -50 }
    relation =
    { tag        = TUR
      value      = 1
    }
    relation = { tag = YEM value = 50 }
    relation = { tag = YUG value = 75 }
  }

  nationalprovinces      = { 525 526 524 523 522 521 520 519 518 517 516 515 513 514 512 379 369 368 531 370 371 378 534
							2326 2325
							542 543 545 544 668 666 381
							372 366 2399 2457 2300
							3056 3057 3058 3059
							3218	3219	3220	3221	3222	3223	3224	3225	3226	3227
							3356
							2622 2621 2871 2870 2623 2624
6525 6546 6547 6548 6549 6550 6551 6552 6553 6554 6555
7123 7125 7126 2583 
3357 3359 3358 7936
3060 367
  }
  ownedprovinces         = { 525  526  524  523  522  521  520  519  518  517  516  515  513  514  512  379  369  368  531  370  371  378  534  398 
                             399  927  933  932  930  929  925  924  923  922  921  920  919  916  917  926  928  931  1017    1033
                             1039 1038  1055 1056 1058
							 2326 2325
							 1408 542 543 545 544 668 666 381
							 952 2399 
							 2621 2622 2623 2624 2635 2870 2871 2886 2887 2888
2889 2890 2891 2892 2893 2894 2895 2896 2916
3056 3057 3058 3059
3218	3219	3220	3221	3222	3223	3224	3225	3226	3227
3356 3357 3358
4535 4536 4537 4538 4539 4540 4541 4542 4543 4544 
4545 4546 4547 4548 4549 4550 4551 4552 4553 4554
4682 4683 4684 4685 4686 4687 4688 4689 4690 4691 
4692 4693 4694 4695 6525 6546 6547 6548 6549 6550 6551 6552 6553 6554 6555 6544 6545 
6938 6939 6940 6941 6942
7123 7124 7125 7126 
7936
7343 7344 7345 7346 7446 7447 7935
                           }

  controlledprovinces    = { 525  526  524  523  522  521  520  519  518  517  516  515  513  514  512  379  369  368  531  370  371  378  534  398 
                             399  927  933  932  930  929  925  924  923  922  921  920  919  916  917  926  928  931  1017    1033
                             1039 1038  1055 1056 1058
							 2326 2325
							 1408 542 543 545 544 668 666 381
							 952 2399 
							 2621 2622 2623 2624 2635 2870 2871 2886 2887 2888
2889 2890 2891 2892 2893 2894 2895 2896 2916
3056 3057 3058 3059
3218	3219	3220	3221	3222	3223	3224	3225	3226	3227
3356 3357 3358
4535 4536 4537 4538 4539 4540 4541 4542 4543 4544 
4545 4546 4547 4548 4549 4550 4551 4552 4553 4554
4682 4683 4684 4685 4686 4687 4688 4689 4690 4691 
4692 4693 4694 4695 6525 6546 6547 6548 6549 6550 6551 6552 6553 6554 6555 6544 6545
6938 6939 6940 6941 6942
7123 7124 7125 7126 
7936
7343 7344 7345 7346 7446 7447 7935
4679 6542 4658 4662 1054 7449
                           }
	claimedprovinces 	= {
							2583 3060 367 31 380 384 389 
							2608 1894 415 1169 665 390 391 664
							3373 3372
							5464 5465 5466 6559
							7937 7270 7269 7315 7961 7163 399 398
							932 933 952 931 930 928 929 927 926 925 922
							924 923 921 920 919 916 917 1017
							2896 2895 2894 2886 2887 2893 2892 2889 2891 2890 2888
							4535 4536 4537 4538 4539 4540 4541 4542 4543 4544 4545 4546 4547 4548 4549 4550 4551 4552 4553 4554
							4599 4600 2897
1044 1048 1049 1042 1043 1050 1045 1046 1047 1053 1052 1051 1054 1033 1038 1039 2342
4658 4659 4660 4661 4662 4663 4664 4665 4666 4667 4668 4669 4670 4671 4672 4673 4674 4675 4676 4677 4678 4679 4680 4682
6539 6540 6541 6542 7445 7448 7449 7446 7346 7447 7935
1056 1058 1055 2916 2635 1035 1037 4683 4684 4685 4686 4687 4688 4689 4690 4691 4692 4693 4694 4695 4696 4697 4698 4699
4700 4701 4713 4714 2810 6543 6544 6545 6938 6939 6940 6941 6942 7343 7344 7345 7442 4712 6943 7450
1408 7124 3360
#527 3215 365 3134 528 2626 3135 #Extra France claims
1893 6558 3366 388 2607 387 6536 3368 1891 3361 291 392 393 7316 2625
2509 3137 3215
#Tunisia
934 935 936 937 938 939 940 941 2820 2821 4533 4534
}

  # ITA 1936 techs
  # ######################
  # Early fighter
	techapps = {  

	# Manufacturing
	5810 5820 5050 5830 5060  
	# Construction Engineering 
	5800 5080 5090
	# Agriculture 
	5700 5710 5010 5020
	# Computers
	5310 54010 54020 54030 
	# Cryptography
	5316 5326 5327 
	# Radar
	
	# Oil Refining
	5190
	# Medicine
	5600 5610 5620 5630
	# Exp. Rocket
	5560

	# Infantry Division  
	1010 1020 1030 1040 1050 1060 1070 1080 1090
	# Mountain Division
	1160 1170 1180 1190 1200 1210 1220 1230 1240
	# Cavalry Division
	13060 13070 13080 1310 1320 1330 1340 1350 1360 1370 
	# Motorized Infantry
	1396
	# Naval Infantry
	1560 1570
	# Paratroopers
	
	# Engineers
	1830 1840 1850 1860
	# Supply 
	1910 1920 1930 1940 1950 1960 1970 1980

	# Tanks
	7600 7610 2620 2010 2630 2640 2646 2650
	# Armored Car 
	2860 2870 2880 2020 
	# Artillery
	2290 2300 2310 2900 2910 2920 2930 
	# Anti-tank Artillery
	
	# Static Anti-Air Artillery 
	2800 2450 21180 21190
	# Anti-Air Artillery
	2810 2820 2510 

	# Hospital System 
	14000 14010 14020
	# Great War Land Doctrines (entente)
	6500 6510 6530 6580 6600 6610 6680 6620 6630 6640 6650 6660 6670 6540 6910
	# WWII Land Doctrines
	6560 6030

	# Light Cruiser 
	3110 3120 3130 3140 3150 3160
	# Battleship 
	3410 3420 3430 3440 3450 3456 3460 3470
	# Battlecruiser  
	3310 3320 3330
	# Heavy Cruiser 
	3210 3220 3230 3240 3250 3260
	# Destroyer 
	3010 3020 3030 3040 3050 3060 
	# Submarine 
	3610 3620 3630 3640 3650
	# Light Carrier 
	12100 
	# Torpedo & ASW 18
	3720 3730 3736 3740 3750 3900
	# Troopships
	3810 3820

	# Naval Doctrines
	# Engagement Theories
	8010 8020 8030 8040 8050 8060 8070 8080
	# Amphibious Warfare
	82300
	# Logistic Support
	82500
	# Naval Interdiction
	8500 8510 8520 8550 8560
	# Trade Interdiction Submarine
	8600 8610
	# Engagement Tactics - Fleet-in-Being column
	8900 8910 8920 8930 8940
	# Naval Supremacy
	8100 8110 8120 8150 8160 8200 8210
	
	# Interceptor Fighter  
	4500 4510 4520 4530 4540 4550 4010 4020
	# Multirole Fighter
	4300 4310 4320 4330 4340
	# Escort Fighter 
	
	# Close Air Support
    4400
	# Tactical Bomber 
	4600 4610 4620 4630 4120 4130
	# Strategic Bomber
	4800 4810 4820
	# Naval Bomber 
	4700 4710 
	# Seaplanes
	4740 4750 4760 4770 4780
	# CAG
	
	# Air Transport 
	4290 4250

	#Air Doctrines - ww2 techs
	27480 27490 27500 27510 27520 27530 27540 27550 27570 27580 27590 27600 9030 9020 27560 27460 27470 9010 
	
	}

  policy =
  { date              = { year = 0 month = january day = 0 }
         democratic        = 5
         political_left    = 2
         freedom           = 7
         free_market       = 5
         professional_army = 5
         defense_lobby     = 3
         interventionism   = 5
  }
	inventions = { 3000027 }

       headofstate            = {  type = 9 id = 25001  }
       headofgovernment       = {  type = 9 id = 25002  }
       foreignminister        = {  type = 9 id = 25003  }
       armamentminister       = {  type = 9 id = 25054  }
       ministerofsecurity     = {  type = 9 id = 25070  }
       ministerofintelligence = {  type = 9 id = 25006  }
       chiefofstaff           = {  type = 9 id = 25007  }
       chiefofarmy            = {  type = 9 id = 25008  }
       chiefofnavy            = {  type = 9 id = 25009  }
       chiefofair             = {  type = 9 id = 25010  }
 
landunit =
       {  id       = {  type = 23500 id = 1  }
         location = 515
         name     = "Superesercito"
         Division =
         {  id      = {  type = 23500 id = 2  }
           name     = "Comando Supremo"
           type     = hq
		   model    = 2 
           extra    = anti_air
           strength = 100
		    brigade_model    = 2 		   
          }
        }
       landunit =
       {  id       = {  type = 23500 id = 3  }
         location = 531
         name     = "Comando Superiore Truppe Alpini"
         Division =
         {  id      = {  type = 23500 id = 4  }
           name     = "1a Divisione Alpini 'Taurinense'"
           type     = bergsjaeger
		   model    = 8 
           strength = 100
          }
         Division =
         {  id      = {  type = 23500 id = 5  }
           name     = "2a Divisione Alpini 'Tridentina'"
           type     = bergsjaeger
		   model    = 8 
           strength = 100
          }
         Division =
         {  id      = {  type = 23500 id = 6  }
           name     = "3a Divisione Alpini 'Julia'"
           type     = bergsjaeger
		   model    = 8 
           strength = 100
          }
         Division =
         {  id      = {  type = 23500 id = 7  }
           name     = "4a Divisione Alpini 'Cuneense'"
           type     = bergsjaeger
		   model    = 8 
           strength = 100
          }
        }
       landunit =
       {  id       = {  type = 23500 id = 8  }
         location = 370
         name     = "Corpo Celere"
         Division =
         {  id      = {  type = 23500 id = 9  }
           name     = "1a Divisione Celere 'Eugenio di Savoia'"
           type     = cavalry
		   model    = 8 
           strength = 100
           extra    = light_armor_brigade
		   brigade_model = 3		   
          }
         Division =
         {  id      = {  type = 23500 id = 10  }
           name     = "2a Divisione Celere 'Emanuele Filiberto Testa di Ferro'"
           type     = cavalry
		   model    = 8 
           strength = 100
           extra    = light_armor_brigade
	       brigade_model = 3		   
          }
         Division =
         {  id      = {  type = 23500 id = 11  }
           name     = "3a Divisione Celere 'Principe Amedeo Duca d'Aosta'"
           type     = cavalry
		   model    = 8 
           strength = 100
           extra    = light_armor_brigade
	       brigade_model = 3		   
          }
        }
       landunit =
       {  id       = {  type = 23500 id = 12  }
         location = 531 
         name     = "I Corpo d'Armata"
         # Gen. C. Vecchiarelli#
         Division =
         {  id      = {  type = 23500 id = 13  }
           name     = "1a Divisione 'Superga'"
           type     = infantry
		   model    = 7 
           extra    = artillery
           strength = 100
		    brigade_model    = 2 		   
          }
         Division =
         {  id      = {  type = 23500 id = 14  }
           name     = "2a Divisione 'Sforzesca'"
           type     = infantry
		   model    = 7 
           strength = 100
          }
        }
	landunit =
       	{  id       = {  type = 23500 id = 15  }
         location = 368 
         name     = "II Corpo d'Armata"
         Division =
         {  id       = {  type = 23500 id = 16  }
           name     = "3a Divisione 'Ravenna'"
           type     = infantry
           strength = 100
		   model    = 7 
           extra    = artillery
	   brigade_model    = 2 
          }
         Division =
         {  id       = {  type = 23500 id = 17  }
           name     = "4a Divisione 'Littorio'"
           type     = motorized
           strength = 100
            model    = 0 
          }
		}
		landunit =
       {  id       = {  type = 23500 id = 18  }
        location = 370 
         name     = "III Corpo d'Armata"
         Division =
         {  id       = {  type = 23500 id = 19  }
           name     = "6a Divisione 'Cuneo'"
           type     = infantry
           strength = 100
	       model    = 7
           extra    = artillery
	   brigade_model    = 2 
          }
         Division =
         {  id       = {  type = 23500 id = 20  }
           name     = "8a Divisione 'Po'"
           type     = infantry
           strength = 100
            model    = 7 
          }
        } 
       landunit =
       {  id       = {  type = 23500 id = 21  }
         location = 378
         name     = "IV Corpo d'Armata"
         Division =
         {  id       = {  type = 23500 id = 22  }
           name     = "7a Divisione 'Lupi di Toscana'"
           type     = infantry
           strength = 100
            model    = 7 
          }
         Division =
         {  id       = {  type = 23500 id = 23  }
           name     = "9a Divisione 'Pasubio'"
           type     = infantry
           strength = 100
	       model    = 7
           extra    = artillery
	   brigade_model    = 2 
          }
         Division =
         {  id       = {  type = 23500 id = 24  }
           name     = "11a Divisione 'Brennero'"
           type     = infantry
           strength = 100
            model    = 7 
          }
        }
       landunit =
       {  id       = {  type = 23500 id = 25  }
         location = 4679 
         name     = "V Corpo d'Armata"
         # Gen. R. Balocco#
         Division =
         {  id      = {  type = 23500 id = 26  }
           name     = "12a Divisione 'Sassari'"
           type     = infantry
	       model    = 7
           strength = 100
           extra    = artillery
	   brigade_model    = 2 
          }
         Division =
         {  id       = {  type = 23500 id = 27  }
           name     = "15a Divisione 'Bergamo'"
           type     = infantry
           strength = 100
            model    = 7 
          }
        }
       landunit =
       {  id       = {  type = 23500 id = 28  }
         location = 512 
        name     = "VI Corpo d'Armata"
        Division =
         {  id		= {  type = 23500 id = 29  }
           name		= "16a Divisione 'Pistoia'"
           type     = infantry
		   model    = 7
          extra    = artillery
           brigade_model = 2
          strength = 100
          }
         Division =
         {  id       = {  type = 23500 id = 30  }
           name     = "17a Divisione 'Pavia'"
           type     = infantry
           strength = 100
            model    = 7 
          }
         Division =
         {  id       = {  type = 23500 id = 31  }
           name     = "18a Divisione 'Messina'"
           type     = infantry
           strength = 100
            model    = 7 
          }
       }
       landunit =
	   {  id       = {  type = 23500 id = 32  }
         location = 513 
         name     = "VII Corpo d'Armata"
         Division =
         {  id           = {  type = 23500 id = 33  }
           name          = "20a Divisione 'Friuli'"
           type          = infantry
		   model    = 7 		   
           strength      = 100
          }
        }
       landunit =
	   {  id       = {  type = 23500 id = 34  }
         location = 515 
         name     = "VIII Corpo d'Armata"
         Division =
         {  id      = {  type = 23500 id = 35  }
           name     = "21a Divisione 'Granatieri di Sardegna'"
           type     = infantry
		   model    = 8 
           strength = 100 
          extra    = artillery
           brigade_model = 3
          }
         Division =
         {  id           = {  type = 23500 id = 36  }
           name          = "22a Divisione 'Cacciatore delle Alpi'"
           type          = infantry
		   model    = 8 		   
           strength      = 100
          }
        }
       landunit =
	   {  id       = {  type = 23500 id = 37  }
         location = 2621 
         name     = "IX Corpo d'Armata"
       Division =
        {  id      = {  type = 23500 id = 38  }
           name     = "23a Divisione 'Ferrara'"
           type     = infantry
		    model   = 7 
          strength = 100
          extra    = artillery
           brigade_model = 2
          }
        }
       landunit =
       {  id       = {  type = 23500 id = 39  }
         location = 521
         name     = "X Corpo d'Armata"
	     Division =
         {  id       = {  type = 23500 id = 40  }
           name     = "25a Divisione 'Bologna'"
           type     = infantry
		   model    = 7 
           strength = 100
          extra    = artillery
           brigade_model = 2
          }
        }
		landunit =
       {  id       = {  type = 23500 id = 41  }
         location = 668 
         name     = "XI Corpo d'Armata"
         Division =
         {  id           = {  type = 23500 id = 42  }
           name          = "10a Divisione 'Piave'"
           type          = infantry
		   model    = 7 		   
           strength      = 100
          }
         Division =
         {  id            = {  type = 23500 id = 43  }
           name          = "13a Divisione 'Re'"
           type          = infantry
	       model         = 7
          extra         = artillery
           brigade_model = 2
           strength      = 100
         }
         Division =
         {  id           = {  type = 23500 id = 44  }
           name          = "14a Divisione 'Isonzo'"
           type          = infantry
		   model    = 7 		   
           strength      = 100
          }
       }
       landunit =
       { id       = {  type = 23500 id = 45  }
         location = 525 
         name     = "XII Corpo d'Armata"
         # Gen. A.Rossi#
         Division =
         {  id       = {  type = 23500 id = 46  }
           name     = "28a Divisione 'Aosta'"
           type     = infantry
		   model    = 7
           strength = 100
          extra         = artillery
           brigade_model = 2
          }
        }
       landunit =
       {  id       = {  type = 23500 id = 47  }
        location = 534
         name     = "XIII Corpo d'Armata"
         # Gen. F Gambelli#
         Division =
         {  id       = {  type = 23500 id = 48  }
           name     = "31a Divisione 'Calabria'"
           type     = infantry
		    model    = 7
          strength = 70
         }
		}  

       landunit =
       {  id       = {  type = 23500 id = 49  }
         location = 4658
         name     = "Comando Superiore della Libia" 
         Division =
         {  id       = {  type = 23500 id = 50  }
           name     = "7a Divisione CC.NN. 'Cirene'"
           type     = infantry
           model    = 7
           strength = 100
          }
       }

       landunit =
       {  id       = {  type = 23500 id = 51  }
         location = 1033 
         name     = "Comando Superiore dell'AOI"
      #Maresciallo Badoglio#
         Division =
         {  id       = {  type = 23500 id = 52  }
           name     = "Comando Superiore dell'AOI"
           type     = hq
           model    = 2
           strength = 100
          }
        }
       landunit =
       {  id       = {  type = 23500 id = 53  }
         location = 4679 
         name     = "I Corpo d'Armata dell'AOI"
         # Gen. Santini
         Division =
         {  id       = {  type = 23500 id = 54  }
           name     = "26a Divisione 'Assietta'"
	   type     = infantry
           model    = 8
           extra = armored_car
           brigade_model = 2		   
           strength = 70
          }
         Division =
         {  id       = {  type = 23500 id = 55  }
           name     = "30a Divisione 'Sabauda'"
           type     = infantry
           model    = 8
           extra = artillery
           brigade_model = 3		
           strength = 100
          }
         Division =
         {  id       = {  type = 23500 id = 56  }
           name     = "5a Divisione Alpini 'Pusteria'"
           type     = bergsjaeger
           model = 9 
           extra = engineer
		   brigade_model = 3		
           strength = 100
          }
         Division =
         {  id       = {  type = 23500 id = 57  }
           name     = "4a Divisione CC.NN. '3 Gennaio'"
           type     = militia
           model = 4 
           strength = 100
          }
         Division =
      {  id       = {  type = 23500 id = 58  }
           name     = "X/XV Battaglioni Indigeni"
           type     = militia
		   model = 3  
           strength = 100
          }
        }
       landunit =
       {  id       = {  type = 23500 id = 59  }
         location = 4679 
         name     = "II Corpo d'Armata dell'AOI"
         # Gen. Maravigna
        Division =
        {  id       = {  type = 23500 id = 60  }
          name     = "19a Divisione 'Gavinana'"
          type     = infantry
          model    = 8
          extra    = artillery
		   brigade_model = 3 
          strength = 100
        }
        Division =
        {  id       = {  type = 23500 id = 61  }
          name     = "24a Divisione 'Pinerolo'"
          type     = infantry
          model    = 8
          strength = 100
           extra = engineer
		   brigade_model = 3
        }
         Division =
         {  id       = {  type = 23500 id = 62  }
           name     = "3a Divisione CC.NN. '21 Aprile'"
           type     = militia
           model = 4 
           strength = 100
          }
        } 
       landunit =
       {  id       = {  type = 23500 id = 63  }
         location = 4679 
         name     = "III Corpo d'Armata dell'AOI"
         # Gen. Bastico
        Division =
        {  id       = {  type = 23500 id = 64  }
          name     = "27a Divisione 'Sila'"
          type     = infantry
          model    = 8
          strength = 100
         }
        }
       landunit =
       {  id       = {  type = 23500 id = 65  }
         location = 7346 
         name     = "IV Corpo d'Armata dell'AOI"
         # Gen. Babbini#
         Division =
         {  id       = {  type = 23500 id = 66  }
           name     = "5a Divisione 'Cosseria'"
           type     = infantry
           model    = 8
           strength = 70
          }
         Division =
         {  id       = {  type = 23500 id = 67  }
           name     = "2a Divisione CC.NN. '28 Ottobre'"
           type     = militia
           model = 4
           strength = 100
          }
         Division =
         {  id       = {  type = 23500 id = 68  }
           name     = "5a Divisione CC.NN. '1 Febbraio'"
           type     = militia
           model = 4
           strength = 100
          }
        }
       landunit =
       {  id       = {  type = 23500 id = 69  }
         location = 7446 
         name     = "Corpo d'Armata Eritreo"
         # Gen. Pirzio Biroli#
         Division =
         {  id       = {  type = 23500 id = 70  }
           name     = "1a Divisione Indigini"
           type     = infantry
           model    = 6
           extra = artillery
           brigade_model = 3 
           strength = 100
          }
         Division =
         {  id       = {  type = 23500 id = 71  }
           name     = "2a Divisione Indigini"
           type     = infantry
           model    = 6
           extra = light_armor_brigade
           brigade_model = 3 
           strength = 100
          }
         Division =
         {  id       = {  type = 23500 id = 72  }
           name     = "1a Divisione CC.NN. '23 Marzo'"
           type     = militia
           model = 4 
           strength = 100
          }
         Division =
         {  id       = {  type = 23500 id = 73  }
           name     = "1o Gruppo di Battaglioni CC.NN. dell'Eritrea"
           type     = militia
           model = 3 
           strength = 100
          }
        }
       landunit =
       {  id       = {  type = 23500 id = 74  }
         location = 7447 
         name     = "Zone di pianura occidentale"
         Division =
         {  id       = {  type = 23500 id = 75  }
           name     = "XXVII/XXVIII Battaglioni Indigeni"
           type     = militia
           model = 3 
           strength = 100
          }
         Division =
         {  id       = {  type = 23500 id = 88  }
           name     = "Cavalleria coloniale Eritrea"
           type     = cavalry
           model = 4 
           strength = 70
          }
        }
       landunit =
       {  id       = {  type = 23500 id = 76  }
         location = 1038 
         name     = "Zone di pianura orientale"
         Division =
         {  id       = {  type = 23500 id = 77  }
           name     = "XIV/XXVI Battaglioni Indigeni"
           type     = militia
           model = 3 
           extra = artillery
           brigade_model = 3 
           strength = 100
          }
        }

       landunit =
       {  id       = {  type = 23500 id = 78  }
         location = 4662 
         name     = "Colonna Graziani"
         # Gen. Graziani#
        Division =
        {  id       = {  type = 23500 id = 79  }
			name     = "29a Divisione 'Peloritana'"
			type     = infantry
			model    = 8
			strength = 100
			extra = armored_car
			brigade_model = 2 		 
         }
        Division =
        {  id       = {  type = 23500 id = 80  }
          name     = "1a Divisione 'Libia'"
          type     = infantry
          model    = 6
         strength = 100
         }
        Division =
        {  id       = {  type = 23500 id = 81  }
          name     = "6a Divisione CC.NN. 'Tevere'"
          type     = militia
          model    = 4
         strength = 100
         }
		} 
       landunit =
       {  id       = {  type = 23500 id = 82  }
         location = 1054 
         name     = "1o Gruppo RCTC"
         Division =
         {  id       = {  type = 23500 id = 83  }
           name     = "1o Gruppo di Battaglioni Regio Corpo Truppe Coloniali"
          type     = militia
           model    = 3
           strength = 100
          }
        }
       landunit =
       {  id       = {  type = 23500 id = 84  }
         location = 4684 
         name     = "2o Gruppo RCTC"
         # Guglielmo Nasi#
         Division =
         {  id       = {  type = 23500 id = 85  }
           name     = "2o Gruppo di Battaglioni Regio Corpo Truppe Coloniali"
           type     = militia
           model    = 3
		   strength = 100
          }
        }

       landunit =
       {  id       = {  type = 23500 id = 86  }
         location = 7449 
         name     = "3o Gruppo RCTC"
         Division =
         {  id       = {  type = 23500 id = 87  }
           name     = "3o Gruppo di Battaglioni Regio Corpo Truppe Coloniali"
           type     = militia
           model    = 3
		   strength = 100
          }
        }

      landunit =
       {  id       = {  type = 23500 id = 89  }
         location = 1039 
         name     = "Bande di Askari eritreo"
         Division =
         {  id       = {  type = 23500 id = 90  }
           name     = "1o Gruppo di Askari eritreo"
           type     = militia
           model    = 2
		   strength = 100
          }
        }

      landunit =
       {  id       = {  type = 23500 id = 91  }
         location = 1056 
         name     = "Bande di Askari somalo"
         Division =
         {  id       = {  type = 23500 id = 92  }
           name     = "5o Gruppo di Askari somalo"
           type     = militia
           model    = 2
		   strength = 100
          }
        }

      landunit =
       {  id       = {  type = 23500 id = 93  }
         location = 1058 
         name     = "Bande di Askari eritreo"
         Division =
         {  id       = {  type = 23500 id = 94  }
           name     = "4o Gruppo Bandes eritreo"
           type     = militia
           model    = 2
		   strength = 100
          }
        }
		
       landunit =
       {  id       = {  type = 23500 id = 500  }
         location = 515
         name     = "XV Corpo d'Armata"
         Division =
         {  id       = {  type = 23500 id = 501  }
           name     = "72a Divisione 'Piacenza'"
           type     = garrison
           model    = 4
		   strength = 100
          }
		 Division =
         {  id       = {  type = 23500 id = 502  }
           name     = "73a Divisione 'Novara'"
           type     = garrison
           model    = 4
		   strength = 100
          }
		 Division =
         {  id       = {  type = 23500 id = 503  }
           name     = "74a Divisione 'Legnano'"
           type     = garrison
           model    = 4
		   strength = 100
          }
		 Division =
         {  id       = {  type = 23500 id = 504  }
           name     = "75a Divisione 'Verona'"
           type     = garrison
           model    = 4
		   strength = 100
          }
		 Division =
         {  id       = {  type = 23500 id = 505  }
           name     = "76a Divisione 'Siena'"
           type     = garrison
           model    = 4
		   strength = 100
          }
		 Division =
         {  id       = {  type = 23500 id = 506  }
           name     = "77a Divisione 'Gaeta'"
           type     = garrison
           model    = 4
		   strength = 100
          }
		 Division =
         {  id       = {  type = 23500 id = 507  }
           name     = "78a Divisione 'Bari'"
           type     = garrison
           model    = 4
		   strength = 100
          }
		 Division =
         {  id       = {  type = 23500 id = 508  }
           name     = "79a Divisione 'Palermo'"
           type     = garrison
           model    = 4
		   strength = 100
          }
		 Division =
         {  id       = {  type = 23500 id = 509  }
           name     = "81a Divisione 'Africa'"
           type     = garrison
           model    = 4
		   strength = 100
          }
		 Division =
         {  id       = {  type = 23500 id = 510  }
           name     = "201a Divisione 'Costiera'"
           type     = garrison
           model    = 4
		   strength = 100
          }
        }

	landunit =
	{ 
		id       = { type = 23500 id = 700 }
		location = 3357 
		name     = "Comando Reggimento San Marco"
			division = { 
				id = { type = 23500 id = 701 }
				name = "1a Reggimento San Marco"
				type = marine 
				model = 2 
				strength = 10 
				experience = 10 
			}
	}  


     
    ####################################################################
       ### Italian Navy OOB ###
       
	navalunit = { 
		id = { type = 23500 id = 178 } 
		name = "Prima Squadra" 
		location = 523 
		base = 523 
		division = { 
			id = { type = 23500 id = 101 } 
			name = "RN Alberico da Barbiano" 
			type = light_cruiser 
			model = 3 
			} 
		division = { 
			id = { type = 23500 id = 102 } 
			name = "RN Alberto da Giussano" 
			type = light_cruiser 
			model = 3 
			} 
		division = { 
			id = { type = 23500 id = 103 } 
			name = "RN Armando Diaz" 
			type = light_cruiser 
			model = 3 
			} 
		division = { 
			id = { type = 23500 id = 104 } 
			name = "RN Luigi Cadorna" 
			type = light_cruiser 
			model = 3 
			} 
		division = { 
			id = { type = 23500 id = 105 } 
			name = "RN Giuseppe Miraglia" 
			type = escort_carrier 
			} 
		division = { 
			id = { type = 23500 id = 106 } 
			name = "VIII Squadriglia Cacciatorpediniere" 
			type = destroyer 
			model = 5
			} 
		} 
	navalunit = { 
		id = { type = 23500 id = 107 } 
		name = "Seconda Squadra" 
		location = 523 
		base = 523 
		division = { 
			id = { type = 23500 id = 108 } 
			name = "RN Pola" 
			type = heavy_cruiser 
			model = 4 
			extra1 = floatplane
			brigade_model1 = 4
			} 
		division = { 
			id = { type = 23500 id = 109 } 
			name = "RN Trento" 
			type = heavy_cruiser 
			model = 3 
			extra1 = floatplane
			brigade_model1 = 4
			} 
		division = { 
			id = { type = 23500 id = 110 } 
			name = "RN Bolzano" 
			type = heavy_cruiser 
			model = 3 
			extra1 = floatplane
			brigade_model1 = 4
			} 
		division = { 
			id = { type = 23500 id = 111 } 
			name = "RN Trieste" 
			type = heavy_cruiser 
			model = 3 
			extra1 = floatplane
			brigade_model1 = 4
			} 
		division = { 
			id = { type = 23500 id = 112 } 
			name = "RN Duca d'Aosta" 
			type = light_cruiser 
			model = 4 
			} 
		division = { 
			id = { type = 23500 id = 113 } 
			name = "RN Muzio Attendolo" 
			type = light_cruiser 
			model = 4 
			} 
		division = { 
			id = { type = 23500 id = 114 } 
			name = "RN Raimondo Montecuccoli" 
			type = light_cruiser 
			model = 4 
			} 
		} 
	navalunit = { 
		id = { type = 23500 id = 115 } 
		name = "Comando Navale Mar Egeo" 
		location = 523 
		base = 523 
		division = { 
			id = { type = 23500 id = 116 } 
			name = "IV Squadriglia Cacciatorpediniere" 
			type = destroyer 
			model = 4 
			} 
		division = { 
			id = { type = 23500 id = 117 } 
			name = "VIII Squadriglia Torpediniere" 
			type = destroyer 
			model = 4
			} 
		} 
	navalunit = { 
		id = { type = 23500 id = 118 } 
		name = "V Gruppo Sottomarini" 
		location = 523 
		base = 523 
		division = { 
			id = { type = 23500 id = 119 } 
			name = "LI Squadriglia Sottomarini" 
			type = submarine 
			model = 1 
			} 
		division = { 
			id = { type = 23500 id = 120 } 
			name = "LII Squadriglia Sottomarini" 
			type = submarine 
			model = 1 
			} 
		} 
	navalunit = { 
		id = { type = 23500 id = 121 } 
		name = "XI Squadriglia Torpediniera" 
		location = 523 
		base = 523 
		division = { 
			id = { type = 23500 id = 122 } 
			name = "XI Squadriglia Torpediniera" 
			type = destroyer 
			model = 4
			} 
		} 
	navalunit = { 
		id = { type = 23500 id = 123 } 
		name = "Comando Navale Libia" 
		location = 523 
		base = 523 
		division = { 
			id = { type = 23500 id = 124 } 
			name = "RN San Giorgio" 
			type = heavy_cruiser 
			model = 1 
			} 
		division = { 
			id = { type = 23500 id = 125 } 
			name = "RN Libia" 
			type = light_cruiser 
			model = 3 
			} 
		division = { 
			id = { type = 23500 id = 126 } 
			name = "I Squadriglia Cacciatorpediniere" 
			type = destroyer 
			model = 0
			} 
		division = { 
			id = { type = 23500 id = 127 } 
			name = "XII Squadriglia Torpediniere" 
			type = destroyer 
			model = 0
			} 
		} 
	navalunit = { 
		id = { type = 23500 id = 128 } 
		name = "VI Gruppo Sommergibili" 
		location = 523 
		base = 523 
		division = { 
			id = { type = 23500 id = 129 } 
			name = "LXI Squadra Sommergibili" 
			type = submarine 
			model = 1 
			} 
		} 
	navalunit = { 
		id = { type = 23500 id = 130 } 
		name = "Comando Navale AOI" 
		location = 523 
		base = 523 
		division = { 
			id = { type = 23500 id = 131 } 
			name = "III Squadriglia Cacciatorpediere" 
			type = destroyer 
			model = 4 
			} 
		division = { 
			id = { type = 23500 id = 132 } 
			name = "V Squadriglia Cacciatorpediere" 
			type = destroyer 
			model = 4 
			} 
		} 
	navalunit = { 
		id = { type = 23500 id = 133 } 
		name = "VIII Gruppo Sottomarini" 
		location = 523 
		base = 523 
		division = { 
			id = { type = 23500 id = 134 } 
			name = "LXXXI Squadra" 
			type = submarine 
			model = 1 
			} 
		division = { 
			id = { type = 23500 id = 135 } 
			name = "LXXXII Squadra" 
			type = submarine 
			model = 1 
			} 
		} 
	navalunit = { 
		id = { type = 23500 id = 136 } 
		name = "Comando Flotta Sommergibili-I Gruppo" 
		location = 523 
		base = 523 
		division = { 
			id = { type = 23500 id = 137 } 
			name = "XI Squadriglia Sommergibili" 
			type = submarine 
			model = 3 
			} 
		division = { 
			id = { type = 23500 id = 138 } 
			name = "XII Squadriglia Sommergibili" 
			type = submarine 
			model = 3 
			} 
		division = { 
			id = { type = 23500 id = 139 } 
			name = "XIII Squadriglia Sommergibili" 
			type = submarine 
			model = 3 
			} 
		division = { 
			id = { type = 23500 id = 140 } 
			name = "XIV Squadriglia Sommergibili" 
			type = submarine 
			model = 3 
			} 
		division = { 
			id = { type = 23500 id = 141 } 
			name = "XV Squadriglia Sommergibili" 
			type = submarine 
			model = 3 
			} 
		division = { 
			id = { type = 23500 id = 142 } 
			name = "XVII Squadriglia Sommergibili" 
			type = submarine 
			model = 3 
			} 
		} 
	navalunit = { 
		id = { type = 23500 id = 143 } 
		name = "Comando Flotta Sommergibili-II Gruppo" 
		location = 523 
		base = 523 
		division = { 
			id = { type = 23500 id = 144 } 
			name = "XXI Squadriglia Sommergibili" 
			type = submarine 
			model = 4 
			} 
		division = { 
			id = { type = 23500 id = 145 } 
			name = "XXII Squadriglia Sommergibili" 
			type = submarine 
			model = 4 
			} 
		} 
	navalunit = { 
		id = { type = 23500 id = 146 } 
		name = "Dip. Mil. Mar. 'Jonio e Basso Adriatico'" 
		location = 523 
		base = 523 
		division = { 
			id = { type = 23500 id = 147 } 
			name = "RN Taranto" 
			type = light_cruiser 
			model = 1 
			} 
		division = { 
			id = { type = 23500 id = 148 } 
			name = "RN Bari" 
			type = light_cruiser 
			model = 2 
			} 
		division = { 
			id = { type = 23500 id = 149 } 
			name = "II Squadriglia Cacciatorpediniere" 
			type = destroyer 
			model = 4
			} 
		division = { 
			id = { type = 23500 id = 150 } 
			name = "RN Zara" 
			type = heavy_cruiser 
			model = 4 
			extra1 = floatplane
			brigade_model1 = 4
			} 
		division = { 
			id = { type = 23500 id = 151 } 
			name = "RN Gorizia" 
			type = heavy_cruiser 
			model = 4 
			extra1 = floatplane
			brigade_model1 = 4
			} 
		division = { 
			id = { type = 23500 id = 152 } 
			name = "RN Fiume" 
			type = heavy_cruiser 
			model = 4 
			extra1 = floatplane
			brigade_model1 = 4
			} 
		division = { 
			id = { type = 23500 id = 153 } 
			name = "XIV Squadriglia Cacciatorpediniere" 
			type = destroyer 
			model = 4
			} 
		} 
	navalunit = { 
		id = { type = 23500 id = 155 } 
		name = "I Squadra di Marina Trasporti" 
		location = 523 
		base = 523 
		division = { 
			id = { type = 23500 id = 156 } 
			name = "Squadrone Sagittario" 
			type = transport 
			model = 1 
			} 
		division = { 
			id = { type = 23500 id = 157 } 
			name = "Squadrone Aventino" 
			type = transport 
			model = 1 
			} 
		division = { 
			id = { type = 23500 id = 158 } 
			name = "4a Flottiglia Torpediniere" 
			type = destroyer 
			model = 0
			} 
		division = { 
			id = { type = 23500 id = 159 } 
			name = "6a Flottiglia Torpediniere" 
			type = destroyer 
			model = 0
			} 
		} 
	navalunit = { 
		id = { type = 23500 id = 160 } 
		name = "II Squadra di Marina Trasporti" 
		location = 523 
		base = 523 
		division = { 
			id = { type = 23500 id = 161 } 
			name = "Squadrone Vallelunga" 
			type = transport 
			model = 1 
			} 
		division = { 
			id = { type = 23500 id = 162 } 
			name = "Squadrone Asmara" 
			type = transport 
			model = 1 
			} 
		division = { 
			id = { type = 23500 id = 163 } 
			name = "1a Flottiglia Torpediniere" 
			type = destroyer 
			model = 0
			} 
		division = { 
			id = { type = 23500 id = 164 } 
			name = "2a Flottiglia Torpediniere" 
			type = destroyer 
			model = 0
			} 
		}             
	navalunit = { 
		id = { type = 23500 id = 165 } 
		name = "1a Squadra di Marina" 
		location = 523 
		base = 523 
		division = { 
			id = { type = 23500 id = 166 } 
			name = "Squadrone Giorgio Orsini" 
			type = transport 
			model = 1 
			} 
		division = { 
			id = { type = 23500 id = 167 } 
			name = "Squadrone Tarquinia" 
			type = transport 
			model = 1 
			} 
		division = { 
			id = { type = 23500 id = 168 } 
			name = "3a Flottiglia Torpediniere" 
			type = destroyer 
			model = 0
			} 
		division = { 
			id = { type = 23500 id = 169 } 
			name = "5a Flottiglia Torpediniere" 
			type = destroyer 
			model = 0
			} 
		} 
	navalunit = { 
		id = { type = 23500 id = 170 } 
		name = "3a Squadra di Marina" 
		location = 523 
		base = 523 
		division = { 
			id = { type = 23500 id = 171 } 
			name = "VI Squadriglia Torpediniere" 
			type = destroyer 
			model = 3 
			} 
		division = { 
			id = { type = 23500 id = 172 } 
			name = "XVI Squadriglia Cacciatorpediniere" 
			type = destroyer 
			model = 4
			} 
		division = { 
			id = { type = 23500 id = 173 } 
			name = "XV Squadriglia Cacciatorpediniere" 
			type = destroyer 
			model = 2
			} 
		} 
	navalunit = { 
		id = { type = 23500 id = 174 } 
		name = "4a Squadra di Marina" 
		location = 523 
		base = 523 
		division = { 
			id = { type = 23500 id = 175 } 
			name = "X Squadriglia Cacciatorpediniere" 
			type = destroyer 
			model = 4
			} 
		division = { 
			id = { type = 23500 id = 176 } 
			name = "RN Bartolomeo Colleoni" 
			type = light_cruiser 
			model = 3 
			} 
		division = { 
			id = { type = 23500 id = 177 } 
			name = "RN Giovanni dalle Bande Nere" 
			type = light_cruiser 
			model = 3 
			} 
		} 
      ### Italian Air OOB ###
       airunit =
       {  location = 370
         base     = 370
         id       = {  type = 23500 id = 201  }
         name     = "1a Zona Aerea Territoriale"
         Division =
         {  id       = {  type = 23500 id = 202  }
           name     = "2a Divisione Caccia 'Borea'"
           strength = 100
           type     = interceptor
           model    = 6
          }
         Division =
         {  id       = {  type = 23500 id = 203  }
           name     = "4a Divisione Bombardieri 'Drago'"
           strength = 100
           type     = tactical_bomber
           model    = 5
          }
        }
       airunit =
       {  location = 525
         base     = 525
         id       = {  type = 23500 id = 204  }
         name     = "2a Zona Aerea Territoriale"
         Division =
         {  id       = {  type = 23500 id = 205  }
           name     = "1a Divisione Caccia 'Aquila'"
           strength = 100
           type     = interceptor
           model    = 6
          }
         Division =
         {  id       = {  type = 23500 id = 206  }
           name     = "3a Divisione Bombardieri 'Centauro'"
           strength = 100
           type     = naval_bomber
           model    = 1
          }
        }
       airunit =
       {  location = 515 
         base     = 515
         id       = {  type = 23500 id = 207  }
         name     = "3a Zona Aerea Territoriale"
         Division =
         {  id       = {  type = 23500 id = 208  }
           name     = "8a Divisione Caccia 'Ibis'"
           strength = 80
           type     = multi_role
           model    = 4
          }
        }
       airunit =
       {  location = 515 
         base     = 515
         id       = {  type = 23500 id = 209  }
         name     = "Regia Aeronautica"
         Division =
         {  id       = {  type = 23500 id = 210  }
           name     = "Comando Servici Aerei Speciali"
           strength = 25
           type     = transport_plane
           model    = 1
          }
        }
       airunit =
       {  location = 534
         base     = 534
         id       = {  type = 23500 id = 211  }
         name     = "Comando Aviazione di Sardegna"
         Division =
         {  id       = {  type = 23500 id = 212  }
           name     = "10a Brigata Caccia 'Marte'"
           strength = 40
           type     = interceptor
           model    = 7
          }
       }

       airunit =
       {  location = 932 
         base     = 932
         id       = {  type = 23500 id = 213  }
         name     = "Comando Aerea della Libia"
         Division =
         {  id       = {  type = 23500 id = 214  }
           name     = "14a Divisione Caccia 'Rex'"
           strength = 80
           type     = multi_role
           model    = 4
          }
        }

       airunit =
       {  location = 1033
         base     = 1033
         id       = {  type = 23500 id = 215  }
         name     = "Comando Aeronautica dell'AOI"
         Division =
         {  id       = {  type = 23500 id = 216  }
           name     = "5a Divisione Bombardieri 'Eolo'"
           strength = 100
           type     = cas
           model    = 0
          }
         Division =
         {  id       = {  type = 23500 id = 217  }
           name     = "6a Brigata Bombardieri 'Falco'"
           strength = 40
           type     = tactical_bomber
           model    = 4
          }
        }

       airunit =
       {  location = 1056 
         base     = 1056
         id       = {  type = 23500 id = 218  }
         name     = "7a Brigata Bombardieri"
      #Bgd. Gen. Ferruccio Ranza
         Division =
         {  id       = {  type = 23500 id = 219  }
           name     = "7a Brigata Bombardieri"
           strength = 40
           type     = tactical_bomber
           model    = 4
          }
        }

	division_development = { 
		id    = { type = 23500 id = 311 } 
		name  = "2a Divisione libica 'Pescatori'" 
		type  = infantry 
		model = 8 
		cost  = 2
		date  = { year = 1936 month = february day = 16 }
		new_model = no
	}
	division_development = { 
		id = { type = 23500 id = 308 } 
		name = "RN Littorio" 
		type = battleship 
		model = 7 
		cost  = 1.2
		date  = { year = 1940 month = may day = 6 }
		new_model = no
	} 
	division_development = { 
		id    = { type = 23500 id = 309 } 
		name  = "RN Vittorio Veneto" 
		type  = battleship 
		model = 7 
		cost  = 1.2
		date  = { year = 1940 month = april day = 28 }
		new_model = no
	} 
	division_development = { 
		id    = { type = 23500 id = 301 } 
		name  = "RN Eugenio di Savoia" 
		type  = light_cruiser 
		model = 4 
		cost  = 0.1
		date  = { year = 1936 month = january day = 16 }
		new_model = no
	}
	division_development = { 
		id    = { type = 23500 id = 302 } 
		name  = "RN Duca degli Abruzzi" 
		type  = light_cruiser 
		model = 4 
		cost  = 0.1
		date  = { year = 1937 month = december day = 1 }
		new_model = no
	}	
	division_development = { 
		id    = { type = 23500 id = 303 } 
		name  = "RN Giuseppe Garibaldi" 
		type  = light_cruiser 
		model = 4 
		cost  = 0.1
		date  = { year = 1937 month = december day = 1 }
		new_model = no
	}	
	division_development = { 
		id    = { type = 23500 id = 304 }
		name  = "RN Conte di Cavour"
		type  = battleship
		model = 5
		cost  = 0.3
		unitcost = no
		date  = { year = 1937 month = june day = 1 }
		new_model = no
    }
    division_development = {
		id    = { type = 23500 id = 305 }
		name  = "RN Giulio Cesare"
		type  = battleship
		model = 5
		cost  = 0.3
		unitcost = no
		date  = { year = 1937 month = june day = 1 }
		new_model = no
	}
	division_development = {
		id = { type = 23500 id = 310 }
		name = "7a Flottiglia Torpediniere"
		type = destroyer
		model = 5
		cost = 0.1
		date = { year = 1936 month = june day = 1 }
	}
	
	# Doria and Duilio's completion dates are bogus.  They actually didn't
	# begin their reconstruction until Apr 1937, and finished in Oct 1940.  
	# We can't easily remove them from the OOB and put them into the build
	# queue, so we're starting them early, and will let them finish 1 year 
	# early.
	division_development = {
		id    = { type = 23500 id = 306 }
		name  = "RN Andrea Doria"
		type  = battleship
		model = 5
		cost  = 0.3
		unitcost = no
		date  = { year = 1939 month = june day = 1 }
		new_model = no
	}
	division_development = {
		id    = { type = 23500 id = 307 }
		name  = "RN Caio Duilio"
		type  = battleship
		model = 5
		cost  = 0.3
		unitcost = no
		date  = { year = 1939 month = june day = 1 }
		new_model = no
	}
	convoy_development = { 
		id = { type = 23500 id = 545 } 
		cost = 0.1
		size = 100 
		type = escorts 
		date  = {  year = 1964 } 
		} 
	convoy_development = { 
		id = { type = 23500 id = 546 } 
		cost = 0.1
		size = 100
		type = transports 
		date  = {  year = 1964 } 
		} 
		
	landdivision = { dormant = yes id = { type = 23500 id = 1000 }  name = "52a Divisione" 				locked = yes	type = garrison			model = 4	strength = 5 }
	landdivision = { dormant = yes id = { type = 23500 id = 1001 }  name = "Guarnigione di Tripoli 1"	locked = yes	type = infantry			model = 4	strength = 5 }
	landdivision = { dormant = yes id = { type = 23500 id = 1002 }  name = "Guarnigione di Tripoli 2"	locked = yes	type = militia			model = 4	strength = 5 }
	landdivision = { dormant = yes id = { type = 23500 id = 1003 }  name = "Guarnigione di Benghazi 1"	locked = yes	type = infantry			model = 4	strength = 5 }
	landdivision = { dormant = yes id = { type = 23500 id = 1004 }  name = "Guarnigione di Benghazi 2"	locked = yes	type = militia			model = 4	strength = 5 }
	landdivision = { dormant = yes id = { type = 23500 id = 1005 }  name = "Guarnigione di Tobruk 1"	locked = yes	type = infantry			model = 4	strength = 5 }
	landdivision = { dormant = yes id = { type = 23500 id = 1006 }  name = "Guarnigione di Tobruk 2"	locked = yes	type = militia			model = 4	strength = 5 }
	landdivision = { dormant = yes id = { type = 23500 id = 1007 }  name = "Guarnigione di Zawiya"		locked = yes	type = militia			model = 4	strength = 5 }
	landdivision = { dormant = yes id = { type = 23500 id = 1008 }  name = "Guarnigione di Khums"		locked = yes	type = militia			model = 4	strength = 5 }
	landdivision = { dormant = yes id = { type = 23500 id = 1009 }  name = "Guarnigione di Misrata"		locked = yes	type = militia			model = 4	strength = 5 }
	landdivision = { dormant = yes id = { type = 23500 id = 1010 }  name = "Guarnigione di Sirt"		locked = yes	type = militia			model = 4	strength = 5 }
	landdivision = { dormant = yes id = { type = 23500 id = 1011 }  name = "Guarnigione di Bin Jawad"	locked = yes	type = militia			model = 4	strength = 5 }
	landdivision = { dormant = yes id = { type = 23500 id = 1012 }  name = "Guarnigione di Brega"		locked = yes	type = militia			model = 4	strength = 5 }
	landdivision = { dormant = yes id = { type = 23500 id = 1013 }  name = "Guarnigione di Adjabiya"	locked = yes	type = militia			model = 4	strength = 5 }
	landdivision = { dormant = yes id = { type = 23500 id = 1014 }  name = "Guarnigione di Marj"		locked = yes	type = militia			model = 4	strength = 5 }
	landdivision = { dormant = yes id = { type = 23500 id = 1015 }  name = "Guarnigione di Beida"		locked = yes	type = militia			model = 4	strength = 5 }
	landdivision = { dormant = yes id = { type = 23500 id = 1016 }  name = "Guarnigione di Derna"		locked = yes	type = militia			model = 4	strength = 5 }
	#landdivision = { dormant = yes id = { type = 23500 id = 1017 }  name = "Guarnigione di Bardia"		locked = yes	type = militia			model = 4	strength = 5 }
	
	landdivision = { dormant = yes id = { type = 23500 id = 1021 }  name = "Guarnigione della Sard. 1"	locked = yes	type = garrison			model = 4	strength = 5 }
	landdivision = { dormant = yes id = { type = 23500 id = 1022 }  name = "Guarnigione della Sard. 2"	locked = yes	type = garrison			model = 4	strength = 5 }
	landdivision = { dormant = yes id = { type = 23500 id = 1023 }  name = "Guarnigione della Sard. 3"	locked = yes	type = garrison			model = 4	strength = 5 }
	landdivision = { dormant = yes id = { type = 23500 id = 1024 }  name = "Guarnigione della Sard. 4"	locked = yes	type = garrison			model = 4	strength = 5 }
	landdivision = { dormant = yes id = { type = 23500 id = 1025 }  name = "Guarnigione della Sard. 5"	locked = yes	type = garrison			model = 4	strength = 5 }
	landdivision = { dormant = yes id = { type = 23500 id = 1026 }  name = "Guarnigione della Sard. 6"	locked = yes	type = garrison			model = 4	strength = 5 }
	
	landdivision = { dormant = yes id = { type = 23500 id = 1101 }  name = "Guarnigione della Patr. 1"	locked = yes	type = garrison			model = 4	strength = 100 }
	landdivision = { dormant = yes id = { type = 23500 id = 1102 }  name = "Guarnigione della Patr. 2"	locked = yes	type = garrison			model = 4	strength = 100 }
	landdivision = { dormant = yes id = { type = 23500 id = 1103 }  name = "Guarnigione della Patr. 3"	locked = yes	type = garrison			model = 4	strength = 100 }
	landdivision = { dormant = yes id = { type = 23500 id = 1104 }  name = "Guarnigione della Patr. 4"	locked = yes	type = garrison			model = 4	strength = 100 }
	landdivision = { dormant = yes id = { type = 23500 id = 1105 }  name = "Guarnigione della Patr. 5"	locked = yes	type = garrison			model = 4	strength = 100 }
	landdivision = { dormant = yes id = { type = 23500 id = 1106 }  name = "Guarnigione della Patr. 6"	locked = yes	type = garrison			model = 4	strength = 100 }
	landdivision = { dormant = yes id = { type = 23500 id = 1107 }  name = "Guarnigione della Patr. 7"	locked = yes	type = garrison			model = 4	strength = 100 }
	landdivision = { dormant = yes id = { type = 23500 id = 1108 }  name = "Guarnigione della Patr. 8"	locked = yes	type = garrison			model = 4	strength = 100 }
	landdivision = { dormant = yes id = { type = 23500 id = 1109 }  name = "Guarnigione della Patr. 9"	locked = yes	type = garrison			model = 4	strength = 100 }
	landdivision = { dormant = yes id = { type = 23500 id = 1110 }  name = "Guarnigione della Patr. 10"	locked = yes	type = garrison			model = 4	strength = 100 }
	landdivision = { dormant = yes id = { type = 23500 id = 1111 }  name = "Guarnigione della Patr. 11"	locked = yes	type = garrison			model = 4	strength = 100 }
	landdivision = { dormant = yes id = { type = 23500 id = 1112 }  name = "Guarnigione della Patr. 12"	locked = yes	type = garrison			model = 4	strength = 100 }
	landdivision = { dormant = yes id = { type = 23500 id = 1113 }  name = "Guarnigione della Patr. 13"	locked = yes	type = garrison			model = 4	strength = 100 }
	landdivision = { dormant = yes id = { type = 23500 id = 1114 }  name = "Guarnigione della Patr. 14"	locked = yes	type = garrison			model = 4	strength = 100 }
	landdivision = { dormant = yes id = { type = 23500 id = 1115 }  name = "Guarnigione della Patr. 15"	locked = yes	type = garrison			model = 4	strength = 100 }
	landdivision = { dormant = yes id = { type = 23500 id = 1116 }  name = "Guarnigione della Patr. 16"	locked = yes	type = garrison			model = 4	strength = 100 }
	landdivision = { dormant = yes id = { type = 23500 id = 1117 }  name = "Guarnigione della Patr. 17"	locked = yes	type = garrison			model = 4	strength = 100 }
	landdivision = { dormant = yes id = { type = 23500 id = 1118 }  name = "Guarnigione della Patr. 18"	locked = yes	type = garrison			model = 4	strength = 100 }
	landdivision = { dormant = yes id = { type = 23500 id = 1119 }  name = "Guarnigione della Patr. 19"	locked = yes	type = garrison			model = 4	strength = 100 }
	landdivision = { dormant = yes id = { type = 23500 id = 1120 }  name = "Guarnigione della Patr. 20"	locked = yes	type = garrison			model = 4	strength = 100 }
	landdivision = { dormant = yes id = { type = 23500 id = 1121 }  name = "Guarnigione della Patr. 21"	locked = yes	type = garrison			model = 4	strength = 100 }
	landdivision = { dormant = yes id = { type = 23500 id = 1122 }  name = "Guarnigione della Patr. 22"	locked = yes	type = garrison			model = 4	strength = 100 }
	landdivision = { dormant = yes id = { type = 23500 id = 1123 }  name = "Guarnigione della Patr. 23"	locked = yes	type = garrison			model = 4	strength = 100 }
	landdivision = { dormant = yes id = { type = 23500 id = 1124 }  name = "Guarnigione della Patr. 24"	locked = yes	type = garrison			model = 4	strength = 100 }
	landdivision = { dormant = yes id = { type = 23500 id = 1125 }  name = "Guarnigione della Patr. 25"	locked = yes	type = garrison			model = 4	strength = 100 }
	landdivision = { dormant = yes id = { type = 23500 id = 1126 }  name = "Guarnigione della Patr. 26"	locked = yes	type = garrison			model = 4	strength = 100 }
	landdivision = { dormant = yes id = { type = 23500 id = 1127 }  name = "Guarnigione della Patr. 27"	locked = yes	type = garrison			model = 4	strength = 100 }
	landdivision = { dormant = yes id = { type = 23500 id = 1128 }  name = "Guarnigione della Patr. 28"	locked = yes	type = garrison			model = 4	strength = 100 }

	landdivision = { dormant = yes id = { type = 23500 id = 11165 } name = "50a Divisione 'Regina'" 	type = infantry			model = 10	}
	
	landdivision = { dormant = yes id = { type = 23500 id = 11174 } name = "1a Divisione 'Superga'" 	type = infantry			model = 10	extra    = artillery	brigade_model    = 2 }
	landdivision = { dormant = yes id = { type = 23500 id = 11175 } name = "131. Divisione 'Centauro'" 	type = armor			model = 1												 }
	landdivision = { dormant = yes id = { type = 23500 id = 11176 } name = "101. Divisione 'Trieste'" 	type = infantry			model = 10	extra    = armored_car	brigade_model    = 4 }
	landdivision = { dormant = yes id = { type = 23500 id = 11177 } name = "80. Divisione 'La Spezia'" 	type = infantry			model = 10	extra    = armored_car	brigade_model    = 4 }
}

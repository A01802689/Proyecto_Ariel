from dagor import JuegoOrugas, JugadorAleatorio, JugadorOrugasInteractivo
#implemmetar mi jugadr de orugas yo solo
#usar adversarial searches apr aimplemevar estrategias ganadoras como minmax?
#el itmepo limite por desicion es de 2 segundos


jugador1 = JugadorOrugasInteractivo("Yo")
jugador2 = JugadorAleatorio("Random")
juego = JuegoOrugas(jugador1, jugador2, 4,4)
juego.inicia() #peido colcar dato de daelta dentro de inicia par que nadie se tad emas de ese timepo en tirar

#renglon clumna si coloco 22 en el tablero, temrinal pues
#cabeza en mayusucla y el cuepro en minuscula
import io
import time
from contextlib import redirect_stdout

from dagor import JuegoOrugas, JugadorOrugasAleatorio
from Equipo12 import JugadorOrugasEquipo12

VECES = 1
RENGLONES, COLUMNAS = 5, 5

if __name__ == '__main__':
    juego = JuegoOrugas(
        JugadorOrugasEquipo12('Equipo 12'),
        JugadorOrugasAleatorio('RandomBoy'),
        RENGLONES, COLUMNAS)

    print(f'Jugando {VECES} partidas en tablero {RENGLONES}x{COLUMNAS}...')
    inicio = time.time()

    salida = io.StringIO()
    with redirect_stdout(salida):   
        tipo, ganados12, ganados_random, empates = juego.inicia(
            veces=VECES, delta_max=2)

    segundos = time.time() - inicio

    if tipo == 'default':
        print('¡DESCALIFICADO! Hubo un error o un tiro pasó de 2 segundos.')
        print(salida.getvalue()[-2000:]) 
    else:
        print(f'Equipo 12 ganó {ganados12} de {VECES} juegos '
              f'contra el jugador aleatorio.')
        print(f'Aleatorio ganó {ganados_random}, empates: {empates}.')
        if ganados12 >= 51:
            print('Resultado: 3 puntos')
        elif ganados12 == 50:
            print('Resultado: 1 punto')
        else:
            print('Resultado: 0 puntos')
    print(f'Tiempo total: {segundos:.1f} segundos')


    tiempo_max = 0
tira_original = JugadorOrugasEquipo12.tira



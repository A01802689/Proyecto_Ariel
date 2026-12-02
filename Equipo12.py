#----------------------------------------------------------
# Project: Adversarial Caterpillars
#
# Date: 02-Dec-2026
# Authors:
#           A01802689 Pablo Alejandro Ortiz Montes
#           A01803181 Alexander Mejia Tovar

#----------------------------------------------------------

from time import perf_counter
from dagor import JugadorOrugas


class JugadorOrugasEquipo12(JugadorOrugas):


    LIMITE_TIEMPO = 1.5 
    GANA = 100000

    class _SinTiempo(Exception):
        pass

    def _vecinos(self, r, c, rens, cols):

        return (((r - 1) % rens, c), ((r + 1) % rens, c),
                (r, (c - 1) % cols), (r, (c + 1) % cols))

    def _cabeza(self, tablero, simbolo):
        for r, ren in enumerate(tablero):
            for c, valor in enumerate(ren):
                if valor == simbolo:
                    return r, c
        return None

    def _distancias(self, tablero, inicio, rens, cols):

        dist = {inicio: 0}
        frontera = [inicio]
        while frontera:
            siguiente = []
            for r, c in frontera:
                d = dist[(r, c)] + 1
                for v in self._vecinos(r, c, rens, cols):
                    if v not in dist and tablero[v[0]][v[1]] == ' ':
                        dist[v] = d
                        siguiente.append(v)
            frontera = siguiente
        return dist


    def heuristica(self, posicion):

        tablero = posicion[1]
        rens = len(tablero)
        cols = len(tablero[0])
        yo = self.simbolo
        otro = self.contrario.simbolo

        mi_cabeza = self._cabeza(tablero, yo)
        su_cabeza = self._cabeza(tablero, otro)
        mis_dist = self._distancias(tablero, mi_cabeza, rens, cols)
        sus_dist = self._distancias(tablero, su_cabeza, rens, cols)

        mias = suyas = 0
        for casilla, d in mis_dist.items():
            if casilla == mi_cabeza:
                continue
            ds = sus_dist.get(casilla)
            if ds is None or d < ds:
                mias += 1
            elif ds == d:

                if posicion[0] == yo:
                    mias += 1
                else:
                    suyas += 1
        for casilla, ds in sus_dist.items():
            if casilla == su_cabeza:
                continue
            if casilla not in mis_dist:
                suyas += 1
            elif ds < mis_dist[casilla]:
                suyas += 1

        mi_movilidad = sum(1 for v in self._vecinos(*mi_cabeza, rens, cols)
                           if tablero[v[0]][v[1]] == ' ')
        su_movilidad = sum(1 for v in self._vecinos(*su_cabeza, rens, cols)
                           if tablero[v[0]][v[1]] == ' ')

        return 10 * (mias - suyas) + (mi_movilidad - su_movilidad)

  
    def _minimax(self, posicion, profundidad, alfa, beta, nivel):
        if perf_counter() > self._limite:
            raise self._SinTiempo()

        posibles = self.posiciones_siguientes(posicion)
        if not posibles:

            if posicion[0] == self.simbolo:
                return -self.GANA + nivel
            return self.GANA - nivel

        if profundidad == 0:
            return self.heuristica(posicion)

        if posicion[0] == self.simbolo:
            valor = -float('inf')
            for p in posibles:
                valor = max(valor, self._minimax(
                    p, profundidad - 1, alfa, beta, nivel + 1))
                alfa = max(alfa, valor)
                if alfa >= beta:
                    break
            return valor
        else:
            valor = float('inf')
            for p in posibles:
                valor = min(valor, self._minimax(
                    p, profundidad - 1, alfa, beta, nivel + 1))
                beta = min(beta, valor)
                if alfa >= beta:
                    break
            return valor
        
    def tira(self, posicion):
        self._limite = perf_counter() + self.LIMITE_TIEMPO
        posibles = list(self.posiciones_siguientes(posicion))
        if len(posibles) == 1:
            return posibles[0]

        mejor = posibles[0]
        vacias = sum(ren.count(' ') for ren in posicion[1])
        profundidad = 1
        try:
            while profundidad <= vacias + 1:
                mejor_valor = -float('inf')
                candidato = posibles[0]
                alfa = -float('inf')
                for p in posibles:
                    v = self._minimax(p, profundidad - 1, alfa,
                                      float('inf'), 1)
                    if v > mejor_valor:
                        mejor_valor = v
                        candidato = p
                    alfa = max(alfa, v)
                mejor = candidato
                # Triunfo o derrota segura: no hace falta buscar más.
                if abs(mejor_valor) >= self.GANA - 1000:
                    break
                # Revisar primero el mejor tiro en la siguiente iteración.
                posibles.remove(mejor)
                posibles.insert(0, mejor)
                profundidad += 1
        except self._SinTiempo:
            pass
        return mejor


""" from dagor import JuegoOrugas, JugadorOrugasAleatorio

if __name__ == '__main__':
    juego = JuegoOrugas(
        JugadorOrugasEquipo12('Equipo 12'),
        JugadorOrugasAleatorio('RandomBoy'),
        5, 8)
    juego.inicia(veces=1, delta_max=2) """
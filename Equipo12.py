#----------------------------------------------------------
# Project: Adversarial Caterpillars
#
# Date: 02-Dec-2026
# Authors:
#           A01802689 Pablo Alejandro Ortiz Montes
#           A01803181 Alexander Mejia Tovar

#----------------------------------------------------------
import math
import time

from dagor.dagor import JugadorOrugas

_PERDER = 1e-7  # preferir perder más tarde (por ply) cuando todo está perdido

class _TiempoAgotado(Exception):
    pass

class JugadorOrugasIntel(JugadorOrugas):
    PRESUPUESTO = 1.0     # segundos por tiro (el límite de main.py es 2 s)
    K_SIGMOIDE = 0.25     # pendiente de la sigmoide sobre la diferencia Voronoi
    MODOS = ('auto', 'expectimax', 'minimax')

    # Parámetros del detector "¿es aleatorio?" (log-verosimilitud)
    _LLR_INICIAL = 0.0    # a priori neutral: equivocarse suponiendo "aleatorio" cuesta mucho
    _LLR_MAX = 5.0
    _EPS_FUERTE = 0.15    # prob. de que un jugador fuerte juegue un tiro claramente peor
    _TOL_BUENO = 0.08     # un tiro es "bueno" si su valor está a esta distancia del mejor
    _FRAC_OBSERVA = 0.12  # fracción del presupuesto para analizar el último tiro rival
    _UMBRAL_PURO = 0.97   # w >= umbral -> expectimax puro; w <= 1-umbral -> minimax

    def __init__(self, equipo, modo='auto', presupuesto=None):
        super().__init__(equipo)
        if modo not in self.MODOS:
            raise ValueError('modo debe ser uno de {}'.format(self.MODOS))
        self.modo = modo
        if presupuesto is not None:
            self.PRESUPUESTO = presupuesto
        self._dims = None
        self._llr = self._LLR_INICIAL
        self._previo = None
        self.ultimo_valor = None      # P(ganar) estimada del último tiro
        self.ultima_profundidad = 0
        self.tiempo_max = 0.0

    # ------------------------------------------------------------------
    # Preparación y utilidades de bitboards
    # ------------------------------------------------------------------
    def _prepara(self, R, C):
        N = R * C
        self._R, self._C, self._N = R, C, N
        self._FULL = (1 << N) - 1
        col0 = 0
        for r in range(R):
            col0 |= 1 << (r * C)
        self._col0 = col0
        self._colL = col0 << (C - 1)
        vec = []
        for i in range(N):
            r, c = divmod(i, C)
            m = 0
            for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                m |= 1 << (((r + dr) % R) * C + (c + dc) % C)
            vec.append(m)
        self._vec = vec
        k = self.K_SIGMOIDE
        self._sig = {d: 1.0 / (1.0 + math.exp(-k * d))
                     for d in range(-N - 2, N + 3)}
        self._dims = (R, C)
        self._previo = None

    def _expande(self, x):
        C, N, FULL = self._C, self._N, self._FULL
        col0, colL = self._col0, self._colL
        return (((x << C) & FULL) | (x >> (N - C))
                | (x >> C) | ((x << (N - C)) & FULL)
                | (((x & ~colL) << 1) | ((x & colL) >> (C - 1)))
                | (((x & ~col0) >> 1) | ((x & col0) << (C - 1))))

    def _voronoi(self, occ, mueve, otro):
        """Celdas alcanzadas primero por 'mueve' menos las de 'otro'
        (los empates son para quien mueve)."""
        libres = self._FULL & ~occ
        ex = self._expande
        fa, fb = mueve, otro
        na = nb = 1
        ca = 1
        cb = 1
        while na or nb:
            na = ex(fa) & libres
            libres &= ~na
            nb = ex(fb) & libres
            libres &= ~nb
            ca += na.bit_count()
            cb += nb.bit_count()
            fa, fb = na, nb
        return ca - cb

    def _decodifica(self, posicion):
        turno, tab = posicion
        R, C = len(tab), len(tab[0])
        if self._dims != (R, C):
            self._prepara(R, C)
        yo = self.simbolo
        el = self.contrario.simbolo
        occ = cab_yo = cab_el = 0
        for r in range(R):
            fila = tab[r]
            base = r * C
            for c in range(C):
                ch = fila[c]
                if ch != ' ':
                    b = 1 << (base + c)
                    occ |= b
                    if ch == yo:
                        cab_yo = b
                    elif ch == el:
                        cab_el = b
        return turno, occ, cab_yo, cab_el

    # ------------------------------------------------------------------
    # API del framework
    # ------------------------------------------------------------------
    def heuristica(self, posicion):
        """Probabilidad estimada (0..1) de que este jugador gane en la
        posición dada, usando el territorio de Voronoi."""
        turno, occ, yo, el = self._decodifica(posicion)
        mueve, otro = (yo, el) if turno == self.simbolo else (el, yo)
        if not (self._vec[mueve.bit_length() - 1] & ~occ):
            return 0.0 if turno == self.simbolo else 1.0
        v = self._voronoi(occ, mueve, otro)
        return self._sig[v] if turno == self.simbolo else self._sig[-v]

    # ------------------------------------------------------------------
    # Modelo del contrario
    # ------------------------------------------------------------------
    def _observa_contrario(self, occ, yo, el, t0):
        """Actualiza la log-verosimilitud (aleatorio vs fuerte) con el último
        tiro del contrario, si se puede reconstruir."""
        p = self._previo
        self._previo = None
        if p is None:
            return
        occ_p, yo_p, el_p = p
        if yo != yo_p or occ != (occ_p | el):
            return                      # otro juego u otra situación
        vec = self._vec
        opciones = vec[el_p.bit_length() - 1] & ~occ_p
        if not (opciones & el):
            return
        n = opciones.bit_count()
        if n < 2:
            return
        # Valor de cada opción del contrario con una búsqueda minimax corta
        # (P(gana Intel) tras cada opción; al contrario le conviene el mínimo).
        opts = []
        m = opciones
        while m:
            b = m & -m
            m ^= b
            opts.append(b)
        w_guardado = self._w
        self._w = 0.0                       # el contrario "fuerte" juega al mínimo
        self._tt = {}
        self._nodos = 0
        self._limite = t0 + self._FRAC_OBSERVA * self.PRESUPUESTO
        valores = None
        libres = self._N - occ_p.bit_count()
        try:
            for d in range(1, libres + 1):
                self._d0 = d + 1
                valores = [self._ev(occ_p | b, yo_p, b, True, d, 0.0, 1.0)
                           for b in opts]
        except _TiempoAgotado:
            pass
        self._w = w_guardado
        self._tt = {}
        if valores is None:
            return
        minimo = min(valores)
        buenos = [i for i, v in enumerate(valores) if v <= minimo + self._TOL_BUENO]
        k = len(buenos)
        if k == n:
            return                          # nada que distinguir
        elegido = opts.index(el)
        eps = self._EPS_FUERTE
        if elegido in buenos:
            llr = math.log((1.0 / n) / ((1 - eps) / k))
        else:
            llr = math.log((1.0 / n) / (eps / (n - k)))
        self._llr = max(-self._LLR_MAX, min(self._LLR_MAX, self._llr + llr))

    def _peso_aleatorio(self):
        if self.modo == 'expectimax':
            return 1.0
        if self.modo == 'minimax':
            return 0.0
        return 1.0 / (1.0 + math.exp(-self._llr))

    # ------------------------------------------------------------------
    # Búsqueda
    # ------------------------------------------------------------------
    def _ev(self, occ, a, b, max_turno, prof, alpha, beta):
        """P(gana Intel).  a = cabeza de Intel, b = cabeza del contrario."""
        self._nodos += 1
        if (self._nodos & 127) == 0 and time.perf_counter() > self._limite:
            raise _TiempoAgotado
        vec = self._vec
        if max_turno:
            moves = vec[a.bit_length() - 1] & ~occ
            if not moves:
                return _PERDER * (self._d0 - prof)
            if prof == 0:
                return self._sig[self._voronoi(occ, a, b)]
            clave = (occ, a, b, 1, prof)
            r = self._tt.get(clave)
            if r is not None:
                return r
            alpha0 = alpha
            mejor = 0.0
            while moves:
                bit = moves & -moves
                moves ^= bit
                v = self._ev(occ | bit, bit, b, False, prof - 1, alpha, beta)
                if v > mejor:
                    mejor = v
                    if v > alpha:
                        alpha = v
                        if v >= beta:
                            return v
            if alpha0 < mejor < beta:
                self._guarda(clave, mejor)
            return mejor

        # --- turno del contrario ---
        moves = vec[b.bit_length() - 1] & ~occ
        if not moves:
            return 1.0
        va = vec[a.bit_length() - 1]
        lista = []
        mm = moves
        while mm:
            bit = mm & -mm
            mm ^= bit
            if not (va & ~(occ | bit)):
                return _PERDER * (self._d0 - prof)   # tiro ganador inmediato
            lista.append(bit)
        if prof == 0:
            return self._sig[-self._voronoi(occ, b, a)]
        w = self._w
        n = len(lista)
        clave = (occ, a, b, 0, prof)
        r = self._tt.get(clave)
        if r is not None:
            return r

        if w >= self._UMBRAL_PURO:                    # expectimax puro (aleatorio)
            s = 0.0
            for i, bit in enumerate(lista):
                rem = n - i - 1
                lo = n * alpha - s - rem
                hi = n * beta - s
                v = self._ev(occ | bit, a, bit, True, prof - 1,
                             lo if lo > 0.0 else 0.0, hi if hi < 1.0 else 1.0)
                s += v
                if s + rem <= n * alpha - 1e-12:
                    return (s + rem) / n
                if s >= n * beta:
                    return s / n
            res = s / n
            self._guarda(clave, res)
            return res

        if w <= 1.0 - self._UMBRAL_PURO:              # minimax puro (fuerte)
            alpha0 = alpha
            mejor = 1.0
            for bit in lista:
                v = self._ev(occ | bit, a, bit, True, prof - 1,
                             alpha, beta if beta < mejor else mejor)
                if v < mejor:
                    mejor = v
                    if mejor <= alpha:
                        return mejor
            if alpha0 < mejor < beta:
                self._guarda(clave, mejor)
            return mejor

        # mezcla: w * promedio + (1 - w) * mínimo, hijos con ventana completa
        s = 0.0
        mn = 1.0
        for i, bit in enumerate(lista):
            v = self._ev(occ | bit, a, bit, True, prof - 1, 0.0, 1.0)
            s += v
            if v < mn:
                mn = v
            rem = n - i - 1
            ub = w * (s + rem) / n + (1.0 - w) * mn
            if ub <= alpha:
                return ub
        res = w * s / n + (1.0 - w) * mn
        self._guarda(clave, res)
        return res

    def _guarda(self, clave, valor):
        if clave[4] < 3:
            return                  # nodos someros: más barato recalcular que guardar
        tt = self._tt
        if len(tt) > 150000:
            tt.clear()
        tt[clave] = valor

    def tira(self, posicion):
        t0 = time.perf_counter()
        turno, occ, yo, el = self._decodifica(posicion)
        self._observa_contrario(occ, yo, el, t0)
        hijos = self.posiciones_siguientes(posicion)
        C = self._C
        # candidatos: (bit destino, hijo del framework)
        cand = []
        mv = self._vec[yo.bit_length() - 1] & ~occ
        while mv:
            b = mv & -mv
            mv ^= b
            r, c = divmod(b.bit_length() - 1, C)
            for h in hijos:
                if h[1][r][c] == turno:
                    cand.append((b, h))
                    break
        if len(cand) == 1:               # tiro forzado
            self._previo = (occ | cand[0][0], cand[0][0], el)
            return cand[0][1]

        self._w = self._peso_aleatorio()
        self._limite = t0 + self.PRESUPUESTO
        self._nodos = 0
        self._tt = {}
        mejor = cand[0]
        mejor_valor = 0.0
        libres = self._N - occ.bit_count()
        d = 1
        usada = 0
        try:
            while d <= libres + 1:
                self._d0 = d
                puntajes = []
                alpha = 0.0
                for b, h in cand:
                    v = self._ev(occ | b, b, el, False, d - 1,
                                 alpha - 1e-9 if alpha > 0.0 else 0.0, 1.0)
                    puntajes.append((v, b, h))
                    if v > alpha:
                        alpha = v
                puntajes.sort(key=lambda s: -s[0])
                mejor = (puntajes[0][1], puntajes[0][2])
                mejor_valor = puntajes[0][0]
                cand = [(s[1], s[2]) for s in puntajes]
                usada = d
                if mejor_valor >= 0.9999 or d >= libres:
                    break                      # victoria demostrada / juego resuelto
                d += 1
        except _TiempoAgotado:
            pass

        self.ultimo_valor = mejor_valor
        self.ultima_profundidad = usada
        self._previo = (occ | mejor[0], mejor[0], el)
        dt = time.perf_counter() - t0
        if dt > self.tiempo_max:
            self.tiempo_max = dt
        return mejor[1] 
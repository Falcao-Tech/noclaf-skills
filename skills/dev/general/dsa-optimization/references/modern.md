# Estado da arte: o que adotar, o que medir e o que ainda é só teoria

Revisado em **2026-12-15**. Use este arquivo quando a escolha clássica já está certa no big-O e ainda falta constante ou memória, ou quando alguém propuser um algoritmo "novo que bate o clássico".

Índice: [Como decidir](#como-decidir) · [Adotar](#adotar-maduro-com-implementação-pronta) · [Medir antes](#medir-antes-ganho-depende-do-caso) · [Só teoria](#só-teoria-não-implemente-em-produção) · [SIEVE](#receita-cache-sieve) · [Eytzinger](#receita-busca-em-array-estático-eytzinger) · [Atualizar](#como-atualizar-este-arquivo)

---

## Como decidir

Complexidade melhor no artigo não é tempo melhor na máquina. Antes de trocar o clássico, exija as três respostas:

1. **Existe medição em tamanho real?** Um artigo só com teoremas não basta. Prefira medição feita por quem não criou o algoritmo.
2. **Existe biblioteca mantida na linguagem do projeto?** Sem ela, o custo de acertar e manter o código entra na conta.
3. **Ganha no seu n e na sua carga?** Meça com `scripts/bench_scaling.py` ou com o trace real. Se não ganhar com folga, fique com o clássico.

## Adotar (maduro, com implementação pronta)

| Problema | Clássico | Opção atual | Quando trocar e o que se perde |
|---|---|---|---|
| filtro "talvez pertence", conjunto **estático** | Bloom (44% acima do mínimo teórico) | **binary fuse filter** (13% acima, ou 8% na variante mais lenta) [1] | o conjunto é conhecido de antemão e pode ser reconstruído. Não aceita inserção: se o conjunto cresce, fique com Bloom ou cuckoo |
| contar distintos | HyperLogLog | **UltraLogLog** (−28% de espaço; −24% com o estimador simples) [2] ou **ExaLogLog** (−43%) [3] | você controla o formato do sketch e guarda muitos deles. Se o banco ou o Redis já entrega HLL, o ganho raramente paga a troca |
| percentil de latência | ordenar; t-digest | **DDSketch**: erro **relativo** garantido e merge exato entre máquinas [4] | p99 em distribuição de cauda longa, agregando vários nós. Para erro de *rank* (posição), use KLL ou REQ [5] |
| política de cache | LRU | **W-TinyLFU** (Caffeine, Otter v2), **S3-FIFO** [6] ou **SIEVE** [7] | veja a [receita](#receita-cache-sieve). Use a biblioteca da linguagem antes de escrever a sua |
| chave → índice, conjunto **estático** e enorme | hash map | **hash perfeito mínimo** (PtrHash: ~2,0–2,4 bits por chave) [8]; comparativo em [9] | as chaves não mudam. Chave de fora do conjunto devolve um índice **qualquer**: guarde a chave ou um fingerprint para conferir |
| ordenação estável | Timsort | **Powersort** (CPython 3.11+), **driftsort/ipnsort** (Rust 1.81+) | já vem na biblioteca padrão: atualize o runtime, não escreva o seu |
| vetores próximos (embeddings) | varredura exata | **HNSW** [10], com quantização binária (ex.: **RaBitQ** [11]) e rerank pelos vetores originais | veja [Busca vetorial](#busca-vetorial) |
| rotas repetidas na mesma malha viária | Dijkstra / A* por consulta | **Customizable Contraction Hierarchies** [12] | grafo quase estático, muitas consultas e pesos que mudam (trânsito): refaz só a etapa de pesos. Para poucas consultas, Dijkstra |

### Busca vetorial

- **Comece pela varredura exata.** Ela dá recall de 100%, e um filtro seletivo (tenant, categoria) com índice comum pode deixar poucos candidatos. O README do pgvector recomenda índice exato no filtro quando a condição casa com uma porcentagem baixa das linhas.
- **HNSW é aproximado.** Meça o recall contra a busca exata nos **seus** dados e ajuste `ef_search`. Sem essa medição, o bug aparece como "a busca não acha", sem erro nenhum.
- **Filtro aplicado depois do índice devolve menos que o LIMIT.** No pgvector, o iterative scan continua a busca até completar o LIMIT ou bater em `hnsw.max_scan_tuples`; ele vem ligado por padrão para HNSW só a partir da **1.0.0** (2026-12-08). Antes disso, use `SET hnsw.iterative_scan = strict_order`. Na 1.0, consultas com filtro de **distância** podem regredir.
- **Recall não é a qualidade final.** Um benchmark de 2026 mostra que recall errou a qualidade do ranking nos dois sentidos [13]. Avalie com a métrica do produto (nDCG, MRR).
- **Índice em disco** (família DiskANN) só quando não cabe em RAM. O resultado depende da dimensão dos vetores e do tamanho de página [14].

## Medir antes (ganho depende do caso)

| Ideia | O que a evidência diz | Regra |
|---|---|---|
| **índice aprendido** (RMI, PGM, ALEX) | ganha em leitura na memória sobre array denso [15]; em disco, a B+tree vai bem na maioria das cargas e cada índice aprendido só ganha em cargas específicas [16] | só para dados estáticos em memória. No banco, fique com B+tree |
| **layout Eytzinger ou S-tree** no lugar da busca binária | ganha com array grande e muitas consultas [17]; números nossos [abaixo](#receita-busca-em-array-estático-eytzinger) | só com perfil mostrando busca binária no topo, em linguagem compilada |
| **heap indexado** no lugar de lazy deletion | ganhou do heap com duplicatas (`heapq` em Python, `std::priority_queue` em C++), medido pelos autores em grafos densos feitos para gerar muitos decrease-key [18] | lazy deletion continua sendo o padrão. Teste o indexado se o heap crescer muito além de V |
| **radix heap / buckets** no Dijkstra | explora que o mínimo nunca diminui [19] | pesos inteiros pequenos e grafo grande |
| **conectividade com remoções** (link-cut, Euler tour trees) | estudo de 2025: nenhuma das soluções testadas está pronta para uso direto em sistemas [20] | prefira offline com DSU; online, meça contra uma BFS simples |
| **cache ajustado por modelo** (S4-FIFO) | eficiência média 26% maior que a do S3-FIFO em 1.035 traces, medida pelos autores [21] | acompanhe; ainda sem adoção que tenhamos encontrado |
| **tiny pointer hash table** | até 89% mais vazão que as concorrentes, medido pelos autores em YCSB [22] | acompanhe; use a Swiss table da linguagem |
| **cache de objetos de tamanhos variados** | em OLAP na nuvem, políticas clássicas que consideram o **tamanho** seguem muito fortes [23] | se os objetos variam muito de tamanho, LRU, SIEVE e S3-FIFO puros otimizam a métrica errada |

## Só teoria (não implemente em produção)

Resultados corretos e importantes, mas que não devem mudar o seu código hoje:

| Resultado | Por que não usar ainda |
|---|---|
| **SSSP abaixo de Dijkstra**: O(m log^(2/3) n) [24], depois O(m √(log n · log log n)) em grafos esparsos [25] | implementação em C++ ficou **3 a 4× mais lenta** que Dijkstra até em malhas viárias de 10 milhões de vértices; os autores da medição estimam o cruzamento da versão de pior caso acima de 10⁶⁷ vértices [26] |
| **Fluxo máximo e custo mínimo em m^(1+o(1))** [27] | o `o(1)` esconde constantes enormes. A versão prática de 2026 (custo mínimo) ganhou do LEMON em 2 de 12 famílias e ficou competitiva em 5 [28]. Use Dinic, push-relabel ou network simplex |
| **Pesos negativos em tempo quase linear** [29] | exige pesos inteiros e tem muitos fatores log. Use Bellman-Ford, ou potenciais de Johnson |
| **Open addressing com ótimo teórico** (elastic/funnel hashing [30], sem tradeoff tempo-espaço [31]) | trata de tabelas quase 100% cheias. As tabelas reais limitam a carga, e o gargalo delas é cache miss |
| **Mochila mais rápida que Bellman** em toda instância [32] | o ganho é log log n / log log log n, invisível na prática. Para subset sum, use bitset |

Se alguém citar uma dessas como motivo para reescrever código, mostre a linha da tabela e proponha o clássico bem implementado.

---

## Receita: cache SIEVE

Uma fila do mais novo ao mais antigo, um bit `visited` por item e um ponteiro (`hand`). O **hit só liga o bit**, sem mover nada: na LRU, todo hit mexe na lista e, com threads, exige lock. Na falta de espaço, a mão anda do mais antigo para o mais novo, desligando bits, e remove o primeiro item já desligado.

```python
class Sieve:
    def __init__(self, cap):
        if cap <= 0: raise ValueError("cap must be positive")
        self.cap, self.map = cap, {}
        s = self.s = [None, None, False, None, None]   # nó: [key, val, visited, newer, older]
        s[3] = s[4] = s                                # sentinela circular
        self.hand = s                                  # s = "comece do mais antigo"

    def get(self, k, default=None):
        n = self.map.get(k)
        if n is None: return default
        n[2] = True                                    # hit NÃO move o nó
        return n[1]

    def put(self, k, v):
        n = self.map.get(k)
        if n is not None:
            n[1], n[2] = v, True; return
        if len(self.map) == self.cap: self._evict()
        s = self.s; old = s[4]                         # insere como o mais novo
        n = self.map[k] = [k, v, False, s, old]
        old[3] = s[4] = n

    def _evict(self):
        s, n = self.s, self.hand
        if n is s: n = s[3]                            # s[3] = mais antigo
        while n[2]:
            n[2] = False; n = n[3]
            if n is s: n = s[3]                        # deu a volta
        self.hand = n[3]                               # guarda ANTES de desligar o nó
        n[4][3], n[3][4] = n[3], n[4]
        del self.map[n[0]]
```

**Bugs:** recolocar a mão no início a cada remoção (vira outro algoritmo); salvar `hand` depois de desligar o nó; mover o nó no hit; remover por `delete`/TTL o nó apontado por `hand` sem avançar a mão antes.

**Taxa de acerto medida** (Zipf 1,0; 100 mil chaves; 1 milhão de acessos; simulação nossa):

| carga | capacidade | LRU | SIEVE |
|---|---:|---:|---:|
| só Zipf | 1.000 | 50,6% | **59,7%** |
| só Zipf | 10.000 | 73,5% | **77,5%** |
| Zipf + varreduras de chaves únicas | 10.000 | 41,7% | **51,1%** |

**Limite:** SIEVE **não é resistente a varredura**. O próprio artigo relata taxa de erro às vezes pior que a da LRU em caches de bloco [7]. Nossa simulação não reproduziu essa perda, então ela não serve de garantia.

**Qual escolher:**
- web, CDN, chave-valor, com código próprio → SIEVE;
- bloco, banco, varreduras → S3-FIFO ou W-TinyLFU;
- existe Caffeine (Java) ou Otter (Go) → use a biblioteca;
- em Python com uma thread, `OrderedDict`/`lru_cache` tem custo parecido: troque pela taxa de acerto, não pela velocidade.

Decida reproduzindo um **trace real**, não com Zipf sintético.

## Receita: busca em array estático (Eytzinger)

Guarda o array ordenado na ordem da BFS da árvore de busca (a mesma numeração do heap). Os próximos níveis ficam juntos na memória, e o prefetch busca a linha de cache antes de ela ser necessária.

```cpp
struct Eytzinger {                                 // C++20, <bit>
    vector<uint32_t> b; size_t n;                  // b[1..n]; filhos de k: 2k e 2k+1
    explicit Eytzinger(const vector<uint32_t>& a) : b(a.size() + 1), n(a.size()) { size_t i = 0; build(a, i, 1); }
    void build(const vector<uint32_t>& a, size_t& i, size_t k) {   // a ordenado; profundidade O(log n)
        if (k > n) return;
        build(a, i, 2 * k); b[k] = a[i++]; build(a, i, 2 * k + 1);
    }
    const uint32_t* lower_bound(uint32_t x) const {    // nullptr se todos < x
        size_t k = 1;
        while (k <= n) {
            __builtin_prefetch(b.data() + k * 16);     // 16 = 64 B / sizeof(uint32_t)
            k = 2 * k + (b[k] < x);
        }
        k >>= countr_one(k) + 1;                       // desfaz as descidas à direita do fim
        return k ? &b[k] : nullptr;
    }
};
```

Tempo por consulta, medido aqui (ns, `uint32_t`, consultas aleatórias independentes, GCC 16 `-O2`, i5-3570K com 6 MB de L3):

| n | `std::lower_bound` | binária sem desvio | Eytzinger |
|---:|---:|---:|---:|
| 10³ | 40 | **15** | 44 |
| 10⁵ | 79 | **41** | 42 |
| 10⁷ | 279 | 409 | **188** |
| 10⁸ | 616 | 860 | **396** |

- **Cabe no cache:** busca binária sem desvio (*branchless*).
- **Muito maior que o cache:** Eytzinger. A versão sem desvio e sem prefetch **perde** até para a `std`, porque a CPU não consegue mais especular o próximo acesso.
- **Consultas em lote:** uma S-tree (nós do tamanho da linha de cache, com SIMD e prefetch) foi de 1150 para 27 ns, mais de 40×, em 4 GB [33]. Grande parte vem do **lote**, não só do layout.
- **O que se perde:** o índice na ordem original (guarde um array paralelo se precisar do rank), a varredura de intervalo contígua e qualquer inserção.

---

## Como atualizar este arquivo

Refaça a busca quando a data do topo tiver mais de 6 meses, ou quando o usuário citar um resultado que não está aqui.

1. Consulte a API do arXiv. Espere pelo menos 3 s entre chamadas; `Rate exceeded` (HTTP 429) não é "sem resultado": espere um minuto e repita. Troque o tema em `ti:`:
   ```bash
   curl -sG https://export.arxiv.org/api/query --data-urlencode 'search_query=cat:cs.DS AND ti:"open addressing"' \
     -d sortBy=submittedDate -d sortOrder=descending -d max_results=20
   ```
   Temas: shortest path, maximum flow, open addressing, perfect hash, approximate membership, cardinality estimation, quantile, cache eviction, sorting, learned index, priority queue, nearest neighbor (este em `cs.DB` e `cs.IR`).
2. Procure medição em ALENEX, SEA, VLDB, SIGMOD, NSDI e SOSP, e as notas de versão das linguagens e bancos usados.
3. Classifique pelas três perguntas de [Como decidir](#como-decidir). Sem medição, vai para "só teoria". Medição só dos autores vai, no máximo, para "medir antes".
4. Leia pelo menos o resumo do artigo antes de citar. Anote o número e a condição em que ele vale.
5. Rode stress test em todo código novo e atualize a data.

## Fontes

1. Graf, Lemire. Binary Fuse Filters. arXiv:2201.01174
2. Ertl. UltraLogLog. arXiv:2308.16862
3. Ertl. ExaLogLog. arXiv:2402.13726
4. DDSketch. arXiv:1908.10693
5. Relative Error Streaming Quantiles (REQ; discute KLL). arXiv:2004.01668
6. FIFO queues are all you need for cache eviction (S3-FIFO). SOSP 2023
7. SIEVE is Simpler than LRU. NSDI 2024 (seção 7.2: não é resistente a varredura)
8. PtrHash. arXiv:2502.15539
9. Modern Minimal Perfect Hashing: A Survey. arXiv:2506.06536
10. HNSW. arXiv:1603.09320
11. RaBitQ. arXiv:2405.12497
12. Customizable Contraction Hierarchies: A Survey. arXiv:2502.10519
13. Evaluating Vector Search at Fixed Retrieval Quality. arXiv:2612.14076
14. Disk-Resident Graph ANN Search: An Experimental Evaluation. arXiv:2603.01779
15. Benchmarking Learned Indexes. arXiv:2006.12804
16. Updatable Learned Indexes Meet Disk-Resident DBMS. arXiv:2305.01237
17. Array Layouts for Comparison-Based Searching. arXiv:1509.05053
18. FastHeapDict. arXiv:2611.00146
19. Exploring Monotone Priority Queues for Dijkstra Optimization. arXiv:2409.06061
20. Experimental comparison of tree-data structures for connectivity on fully-dynamic graphs. arXiv:2501.02278
21. Learning-Augmented Heuristics (S4-FIFO). arXiv:2608.27975
22. Succinct and Fast Tiny Pointer Hash Tables. arXiv:2607.28892
23. Cache Replacement in Direct-Access Cloud OLAP. arXiv:2611.33977
24. Breaking the Sorting Barrier for Directed SSSP. arXiv:2504.17033
25. A Faster Directed Single-Source Shortest Path Algorithm. arXiv:2602.07868
26. Implementation and Brief Experimental Analysis of the Duan et al. Algorithm. arXiv:2511.03007
27. Maximum Flow and Minimum-Cost Flow in Almost-Linear Time. arXiv:2203.00671
28. A Practical Combinatorial Interior Point Method for Minimum-Cost Flow. arXiv:2610.18328
29. Negative-Weight SSSP in Near-linear Time. arXiv:2203.03456
30. Optimal Bounds for Open Addressing Without Reordering. arXiv:2501.02305
31. Incremental Open Addressing Has No Time-Space Tradeoff. arXiv:2611.04186
32. Faster Pseudopolynomial Time Algorithm for Knapsack. arXiv:2612.12790
33. Static search trees: 40x faster than binary search. curiouscoding.nl/posts/static-search-tree

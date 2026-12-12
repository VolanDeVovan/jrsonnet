# DESLOP_FINDINGS — проверка диагностик deslop-please

Объект: `deslop-please` 0.2.0 (исходники `main 1833797`), запуск на коммите jrsonnet `c6e9954a78c1636d55d26939e11eebb3b5d7639c`.
Запуск воспроизводит 27 диагностик: `module-cycle` 4, `tangle` 8, `field-leak` 8, `wide-directory` 3, `shallow-module` 2, `long-file` 2 (`audit/deslop-mre/jrsonnet.txt`).
Все рёбра и SCC перепроверены независимо: по исходникам вручную и по SCIP-индексу `rust-analyzer` (`audit/tools/graph.py`).

## A. Классификация диагностик

Классы: **К+** — корректна и полезна; **К−** — корректна, но рефакторинг нецелесообразен; **КН** — корректна и отражает необходимую связность; **НК** — некорректна; **НМ** — основана на неполной модели зависимостей.

| # | диагностика | проверка | класс | комментарий |
|---|---|---|---|---|
| 1 | `module-cycle`: 16 модулей `jrsonnet_evaluator` | SCC совпадает с независимым графом (те же 16 модулей) | КН + К+ в малой части | ядро (`evaluate ↔ function ↔ lib`, `val ↔ obj ↔ ctx ↔ function`) необходимо; показанная «первая связь» `analyze → arr` через `arridx` — самое слабое и случайное ребро; минимальное число обратных рёбер 27 из 97, цикл не снимается локальной правкой |
| 2 | `module-cycle`: 16 модулей `jrsonnet_gc` | SCC совпадает | КН | крейт — одно ядро; показанное ребро `backend → barrier` (`RememberedCell`) устранимо, SCC от этого не меняется (ветка `audit/gc-backend-contract`) |
| 3 | `module-cycle`: `ast, generated, language` | на уровне файлов цикла нет: `generated::syntax_kinds ← language ← ast ← generated::nodes` | НМ | артефакт схлопывания каталога `generated/` в одну вершину; дополнительно это сгенерированный код. Устранение переносом файла — подгонка под линтер (отклонено, ветка `audit/rowan-generated-layout`) |
| 4 | `module-cycle`: `event, marker, parser` | SCC подтверждена на уровне файлов | К+ | реальный дефект раскладки: `event.rs` зависит от `parser.rs` только из-за места определения `Parse`/`SyntaxError`; устранён в `audit/rowan-parser-layers` |
| 5 | `tangle`: 140 вещей, 23 модуля (evaluator) | независимый граф даёт 194 вещи (линтер занижает: макросы, неразрешённые методы) | КН | значения, окружения, функции, объекты, состояние и вычислитель взаимно рекурсивны по семантике языка |
| 6 | `tangle`: 13 вещей в `analyze` | SCC вызовов 14 функций | КН | рекурсивный обход AST; срабатывает по порогу 7 |
| 7 | `tangle`: 22 вещи, 2 модуля (`analyze`, `lir`) | рёбра `ExprId → Code → LExpr → L* → ExprId` верны | К+ в части «2 модуля», КН в остальном | рекурсивность IR необходима; разрез по двум модулям — нет. После `audit/eval-lir-model` диагностика превращается в «22 things, all in `lir`» — она не исчезает и не должна |
| 8 | `tangle`: 64 вещи, 16 модулей (gc) | независимый граф: 71 | КН | см. №2 |
| 9 | `tangle`: 20 вещей в `jrsonnet_ir::expr` | SCC типов 22 | КН | рекурсивный AST; срабатывание только по порогу |
| 10 | `tangle`: 17 вещей в `jrsonnet_ir_parser` | SCC вызовов 17 | КН | рекурсивный спуск |
| 11 | `tangle`: 54 вещи в `generated::nodes` | SCC 54 | КН + НМ | сгенерированные узлы рекурсивной грамматики; у линтера нет исключения для сгенерированного кода |
| 12 | `tangle`: 15 вещей, 2 модуля (`parser`, `marker`) | SCC вещей 29 (линтер занижает) | К+ в части «2 модуля», КН для рекурсивного спуска | после `audit/rowan-parser-layers`: «8 things, all in `grammar`» |
| 13–16 | `field-leak`: `AnalysisStack::{closure_stack, code, local_by_name, local_defs}` | поля читаются свободными функциями того же файла | К− | состояние одного прохода в одном файле; инкапсуляция не даёт выигрыша, пока проход не делится |
| 17 | `field-leak`: `TypeLocError::1` | `typed/mod.rs:98` | К− | доступ к полю кортежной структуры в том же модуле |
| 18 | `field-leak`: `HeapInner::globals` | `global.rs:103, 121` | К+ (слабо) | `Global` работает со слотами кучи напрямую; метод-аксессор был бы уместен, на SCC не влияет |
| 19 | `field-leak`: `InlineSlots::head` | `ctx.rs:192` | К− | `unsafe`-раскладка слотов, локальна |
| 20 | `field-leak`: `KindsSrc::nodes` | `xtask/src/sourcegen/mod.rs:127` | К− | инструментальный код |
| 21 | `shallow-module`: `jrsonnet_gc::thread` | 10 из 16 функций `pub(crate)` | К− | модуль — тонкая обвязка TLS по построению |
| 22 | `shallow-module`: `jrsonnet_stdlib::manifest` | 22 из 44 | К− | набор builtin-функций, «широкий» интерфейс — это его назначение |
| 23–25 | `wide-directory`: evaluator, gc, stdlib `src/` | 21, 19, 16 элементов | К− | порог 15; для gc косвенно отражает отсутствие подкаталогов у единого ядра |
| 26 | `long-file`: `analyze.rs` (2404) | — | К+ | файл содержал и модель IR, и проход; после `audit/eval-lir-model` 1963 строки, диагностика исчезает (это побочный эффект, не цель) |
| 27 | `long-file`: `generated/nodes.rs` (3134) | — | НМ | сгенерированный файл |

Итог по первоначальной диагностике: все названные в ней рёбра существуют (таблица §10 ниже), но три из четырёх `module-cycle` выбирают в качестве «первой связи» наименее существенное ребро, а четвёртый (`ast/generated/language`) не является циклом файлов.

## B. Сверка графа линтера с rust-analyzer

Данные: `audit/data/deslop-vs-ra.txt`.

- Все рёбра между модулями, которые видит линтер, есть и в графе rust-analyzer (ложных рёбер на уровне пар модулей в jrsonnet нет).
- Линтер не видит часть рёбер внутри тех же SCC. Evaluator: `evaluate → arr` (44 упоминания, вызовы методов `LocalArr`), `analyze → function` (макрос `names!`), `error → obj`, `function → typed`, `manifest → {arr, obj}`, `stdlib → {arr, obj}`, `typed → {arr, function}`, `val → typed`, `integrations → arr`. GC: `barrier → heap`, `buffer → heap`, `istr → heap`.
- По общим рёбрам линтер насчитывает примерно половину упоминаний: evaluator 1363 против 2844, gc 628 против 1080, rowan 667 против 801.
- Размер `tangle`: 140 против 194 вещей (evaluator), 64 против 71 (gc).
- Состав модульных SCC при этом совпадает полностью: пропуски не меняют вывод о составе циклов, но занижают их «вес» и скрывают часть рёбер, которые пришлось бы разворачивать.

## C. Реакция линтера на экспериментальные ветки

| ветка | module-cycle | tangle | long-file | всего |
|---|---|---|---|---:|
| base `c6e9954a` | 4 | 8 | 2 | 27 |
| `audit/eval-lir-model` | 4 (evaluator: те же 16) | 8 («22, 2 модуля» → «22, all in `lir`») | 1 | 26 |
| `audit/gc-backend-contract` | 4 (gc: те же 16) | 8 | 2 | 27 |
| `audit/rowan-parser-layers` | 3 (нет `event, marker, parser`) | 8 («15, 2 модуля» → «8, all in `grammar`») | 2 | 26 |
| `audit/rowan-generated-layout` (отклонена) | 2 | 8 | 2 | 25 |

Число диагностик приведено как наблюдение, а не как критерий: ветка `rowan-generated-layout` даёт лучший счёт и при этом отклонена, ветка `gc-backend-contract` счёт не меняет.

## D. Минимальные воспроизводимые примеры

Каталог `audit/deslop-mre/` (каждый пример — отдельный крейт, рядом `out.txt` с фактическим выводом; сводка — `audit/deslop-mre/RESULTS.txt`). Запуск: `audit/deslop-mre/tools/run.sh audit/deslop-mre/<пример>` (в скрипте задан путь к бинарю из nix store; при другом расположении поправить переменную `B`).

Ниже — полный отчёт аудита фронтенда анализатора.

---


Объект: `deslop-please` 0.2.0, исходники `main 1833797` (`исходники deslop-please`). Ссылки `файл:строка` без префикса относятся к `deslop-src/src/`; `R/` = `treesitter/lang/rust/`, `B/` = `treesitter/bind/`. Бинарь на каждом MRE реально запущен, вывод лежит рядом (`out.txt`, `out.ir.jsonl`). MRE скомпилированы `rustc --emit=metadata` без ошибок; `mre-bypass-crates` (два крейта) компиляцией не проверялся.

## 0. Устройство фронтенда

1. **Discovery** (`R/discovery.rs`). Cargo не вызывается, `Cargo.toml` читается как TOML. Корни пакета: lib, бинарники, `build.rs` (`:177`), examples (`:197`), tests/benches (`:208`). Все корни обходятся с одним узлом-модулем, корнем пакета (`walk_root`, `:506-516`). Модули находятся только как `mod_item`, прямые дети файла или inline-модуля (`:566-570`).
2. **Lowering** (`R/lower/`). Item → def; пути, типы, поля, вызовы получают метку «спросить символ». `use` → запись импорта, не ссылка (`R/lower/mod.rs:189`).
3. **Binding** (`B/`). Имена разрешаются по таблицам объявлений, импортов, glob'ов, re-export'ов до неподвижной точки (`B/scope.rs:149-201`). Для `x.method()` есть локальный вывод типов без компилятора (`B/env.rs:321`, `:755`). Тип получателя не выведен → символа нет → ребра нет. Сопоставления «по имени метода» нет.
4. **Analysis** (`analysis/code.rs`). Ссылка имеет `from` (модуль, где написан код) и `holder` (item-владелец). У заголовка `impl`, модуля и пакета `holder = None` (`analysis/code.rs:57`, `:78`).
5. **module-cycle** работает по `from` и модулю определения (`lint/cycles.rs:17-33`); **tangle** по `holder` → вещь (`graph/mod.rs:95-157`), сквозь функции-forwarder'ы (`graph/mod.rs:135-185`, `analysis/wrappers.rs:50-89`).

Парные MRE: кейс = модули `<кейс>_a` и `<кейс>_b`; `b` зависит от `a` просто, `a` от `b` — проверяемой конструкцией. В каждом крейте есть видимый контроль `*00_control`.

## 1. Разрешение имён

**Механизм.** `B/emit.rs:225-358`; получатель → тип (`B/env.rs:755`) → член типа (`B/env.rs:638`). Контейнеры из списка `HOLDERS` просматриваются насквозь (`B/types.rs:273`, `:319`); часть методов std «прозрачна» (`B/env.rs:735`, `:884`). Локалы функции — одна плоская карта имя → тип.

**MRE:** `mre-names/` (`symbols.txt`), `mre-names-pairs/`.

| Конструкция | Результат |
|---|---|
| метод на типизированном параметре, локале из конструктора/функции, цепочке | разрешено |
| переменная `for`, `if let Some`, `let-else`, кортеж | разрешено |
| замыкание в комбинаторе (`iter().map(\|s\| s.m())`) | разрешено (`R/lower/locals.rs:22`) |
| trait-метод на конкретном типе | `<S as T>::tm` |
| `dyn Trait`, `impl Trait` | метод объявления трейта |
| UFCS, `<S as T>::C`, `<S as T>::Out`, `Self::…` | разрешено |
| одноимённые методы разных типов | разрешено верно, по типу |
| параметр замыкания вне комбинатора (`with(\|s\| s.m())`) | **не разрешено** |
| default-метод трейта на конкретном типе | **не разрешено** |
| generic `X: T`: `x.tm()`, `X::sm()`, `X::C` | **не разрешено** |
| `Alias::new()` через type alias | **не разрешено** |
| голый идентификатор в ветке match / теле замыкания | **не разрешено** |
| `Some(x).unwrap().m()`, `generic::<S>().m()` | **не разрешено** |
| struct-паттерн `E::C { s } => s.m()` | **не разрешено** |
| своя Deref-обёртка `MyBox<S>` | **не разрешено** |
| затенение локала | **ложно**: `S::m` вместо `Other::m` |
| generic-параметр с именем видимого типа | **ложно**: разрешён в этот тип |
| `HashMap<u32, Other>.len()` | **ложно**: `Other::len` |

Факт `mre-names-pairs/out.txt`: module-cycle для `n00_control`, `n07_false_holder_peel` (**ложный**: «uses … by 1 item: B::len»), `n08_false_shadow` (**ложный**: «ping uses B::step»), `n09_impl_header`. В `n07` и `n08` реальный граф модулей — только `b → a`.

Пропущены module-cycle: `n01` (параметр замыкания), `n02` (default-метод), `n03` (alias), `n04` (ветка match), `n05` (generic-проход), `n06` (struct-паттерн). Для `n02`, `n03`, `n04` нет и tangle. Для `n01`, `n05`, `n06` tangle найден только через вспомогательную функцию в корне крейта, то есть случайно.

`n09`: `impl b::Tr for A {}` в `a` даёт module-cycle, но не tangle — заголовок impl'а не принадлежит вещи.

**jrsonnet:** 8966 вызовов методов в не-тестовом коде, разрешено 2060. Около 1435 неразрешённых имеют имя метода рабочего пространства, не входящее в мой список ~250 имён std (`kind` 98, `len32` 74, `expr` 65, `root` 61, `get32` 52, …). Оценка грубая.

**Вывод.** Ложных рёбер по совпадению имени нет. Ложные рёбра трёх видов есть (два подтверждены ложным module-cycle, третий — только на уровне символов). Пропуски систематические. `dyn`/`impl Trait` → ребро на трейт: корректная статическая модель.

## 2. Макросы

**Механизм.** `macro_rules!` пропускается целиком (`R/lower/mod.rs:196`). Аргументы вызова заново парсятся как выражения (`R/lower/expr.rs:525-563`); внутри ничто не item и не импорт (`R/lower/expr.rs:366`, `R/lower/mod.rs:592`). Аргументы атрибутов — текст; символ только у пути атрибута с `::` (`R/lower/mod.rs:562`). `include!` не читается.

**MRE:** `mre-macros/`. Видны: `m00_control`, `m02` (выражение в аргументах), `m03` (DSL-подобные аргументы) — оба линта; `m08` (макрос на уровне модуля) — только module-cycle. **Не видны совсем:** `m01` (тело `macro_rules!`), `m04` (item, определённый макросом), `m05` (`include!`), `m06` (`mod` внутри вызова макроса — файлы не читаются).

**jrsonnet.** 42 `macro_rules!` (8 в `jrsonnet-gc/src/trace.rs`, 4 в `jrsonnet-evaluator/src/typed/conversions.rs`); их тела с `$crate::typed::Either`, `$crate::error::Error::from`, `$crate::__build::take` невидимы. Аннотаций: 424 `derive`, 164 `builtin`, 162 `typed`, символов не несёт ни одна. `#[builtin]`/`Typed` — это в основном `jrsonnet-stdlib` (165 мест), в evaluator 2; зависимости там межкрейтовые, линтер их и так не проверяет. Из примерно 1670 вызовов макросов у 774 разбор аргументов содержит узлы `ERROR` (частичный разбор; пример — `impl_context_initializer!`, `jrsonnet-evaluator/src/lib.rs:166`).

**Вывод.** Видно только то, что написано в аргументах вызова и парсится как выражение.

## 3. Сгенерированный код, `build.rs`, `OUT_DIR`

**Механизм.** Исключения нет: в исходниках линтера `generated|linguist|DO NOT EDIT` встречается только в комментариях про глубину стека (`treesitter/mod.rs:39`, `:62`). Доступны `--ignore <lint>`, `--allow <файл>`, позиционный `[crate_or_mod]`, `exclude` в `[workspace]`.

**MRE:** `mre-generated/`. Факт:
```
error[module-cycle]: 2 modules in `generated` use each other in a circle
  = note: src/ast.rs:1:1: `ast` uses `generated` by 1 item: Kind
  = note: src/generated/nodes.rs:8:1: `generated` uses `ast` by 1 item: AstNode
```
Шапка `@generated … DO NOT EDIT` и `.gitattributes` игнорируются. `include!(concat!(env!("OUT_DIR"), …))` невидим. В IR `build.rs` и `examples/demo.rs` имеют `module: "generated"` (корень библиотеки), `examples/common/mod.rs` → `generated::common` (слит с библиотечным `common`). Путь `crate::shared` в `src/common.rs` разрешён в `generated::shared#2` — функцию из `build.rs`.

**jrsonnet.** `rowan-parser/src/generated/*` анализируется как рукописный код: module-cycle `ast, generated, language`; tangle «54 things … all in `generated::nodes`»; long-file `nodes.rs` (3134 строки). `jrsonnet-evaluator/build.rs` и `xtask/build.rs` слиты с корнями крейтов (`jrsonnet_evaluator::main`, `xtask::main#2`), без последствий для диагностики.

## 4. Re-exports, glob, `use super::*`, alias

**Механизм.** Re-export прослеживается до def'а (`B/scope.rs:149-201`); цель module-cycle — модуль, где def написан. Любой модификатор видимости = экспорт (`R/lower/mod.rs:258`, `:685`). Glob смотрит только в экспорт цели (`B/scope.rs:394`, `:428`). Alias — отдельный def; сквозь него смотрит только вывод типов (`B/types.rs:381`, `:562`). Дефект: в `type A = B;` голый `B` считается именем определения (`R/lower/types.rs:339-356`).

**MRE:** `mre-reexports/`.

| Кейс | Ситуация | Результат |
|---|---|---|
| `r01`, `r07`, `r09` | имя взято через фасад / `pub(crate) use … as` / корень крейта | цикл `{def, user}`, фасад не участвует |
| `r03` | `use b::*` | виден |
| `r05` | `pub type Alias = crate::r05_b::B;` в `h` | цикл из 3 модулей `a, b, h` |
| `r06` | `use …::B; pub type Alias = B;` | **не найден** |
| `r02` | фасад `pub use def::Thing` + `def` использует константу фасада | **не найден** |
| `r04` | `use super::*` приносит приватный импорт родителя | **не найден** |
| `r08` | `use b::Ext; 1u32.twice()` | **не найден** |

**Вывод.** Ссылка приписывается модулю определения, не re-export'а — так задумано (`lint/cycles.rs:1-5`). Следствие: фасад из `pub use` не имеет исходящих рёбер. Тип через alias приписывается модулю alias'а. Потеря ребра при голом alias'е и `use super::*` — дефекты.

## 5. cfg

**Механизм.** Одна конфигурация: цель хоста, default-features пакета, флаги CLI, `RUSTFLAGS` (`main.rs:104-107`, `R/cfg.rs:519`, `:586`). Предикат считается для обычной и тестовой сборки. `test` → только тестовая (`R/cfg.rs:165`); `debug_assertions` → всегда (`:168`); `miri|clippy|doc…` → никогда (`:169`); неизвестный ключ → false (`:170`); `feature` → по features своего пакета (`:177`), без объединения по workspace. «Собирается» = обычная или тестовая (`R/cfg.rs:61`). `cfg_attr(…, path)` поддержан (`R/cfg.rs:267`). Имена `tests`, `test`, `*_tests`, `test_*` считаются тестовыми без `cfg(test)` (`R/discovery.rs:644`, `:679`; `B/mod.rs:416-422`; `R/lower/mod.rs:147`).

**MRE:** `mre-cfg/`.

| Запуск | Найдено |
|---|---|
| по умолчанию | `g3`, `g6` |
| `--features alt` / `--all-features` | + `g1_backend,g1_user`, + `g5` |
| `--features extra` | как по умолчанию |
| `RUSTFLAGS="--cfg has_fast"` | + `g4` |

- `g1` (взаимоисключающие backend'ы): виден только вариант выбранной конфигурации; `--all-features` отбрасывает ветку `not(feature)`.
- `g2` (`cfg(test)`) не считается, `g6` (`not(test)`) считается, `g5` (`cfg_attr path`) работает — корректно.
- `g3` (`cfg(any(test, feature = "extra"))`): цикл показан по умолчанию, хотя в обычной сборке кода нет.
- `g4` (cfg из build-скрипта): в реальной сборке код есть, линтер его не видит без ручного `RUSTFLAGS`.

**jrsonnet-gc.** По умолчанию `backend/mmtk/*` в IR нет; `Backend` разрешён в `MarkSweep`. С `-F mmtk` ошибок 27, tangle в gc: 69 вещей / 21 модуль с членами `backend::mmtk::*` (по умолчанию 64 / 16). Модулей с тестовым именем без `cfg(test)` нет (`rowan-parser/src/tests.rs`, `formatter/src/tests.rs` начинаются с `#![cfg(test)]`).

## 6. Вложенность

**Механизм.** `siblings` (`lint/cycles.rs:56-66`): общий предок модуля-пользователя и модуля определения; если он совпал с одним из них или это workspace — ребра нет; иначе ребро между детьми предка.

**MRE:** `mre-nesting/`.

| Вариант | module-cycle | tangle |
|---|---|---|
| `v1` файлы, `v2` inline, `v6` `#[path]` | да | да |
| `v7` глубокие `a::x` ↔ `b::y` | да, между `a` и `b` | да |
| `v3` `b` внутри `a` | нет | да |
| `v5` `a` перенесён в корень крейта | нет | да |
| `v4` один модуль | нет | нет |
| `v8a` цикл только на уровне модулей, соседи | да | нет |
| `v8b` то же, `b` внутри `a` | нет | нет |

**Вывод.** Inline и `#[path]` корректны. Ребро модуль ↔ потомок никогда не образует module-cycle (так задумано) и работает как обход; tangle остаётся, только если есть цикл вещей.

## 7. Обходы

| Приём | MRE | module-cycle | tangle |
|---|---|---|---|
| контроль | `mre-bypass/y00` | да | да |
| один модуль | `mre-nesting/v4` | гаснет | гаснет (≤ 7 вещей) |
| вложение / перенос в родителя | `v3`, `v5`, `v8b` | гаснет | остаётся при цикле вещей |
| `dyn Trait` | `y01` | гаснет | гаснет |
| generic `P: Trait` | `y02` | гаснет | гаснет |
| fn-указатель | `y03` | гаснет | гаснет |
| callback `&dyn Fn` | `y04` | гаснет | гаснет |
| extension trait для своего типа | `y05` | **остаётся** | **остаётся** |
| функция-forwarder | `y06` | остаётся | гаснет |
| `impl`-блок в чужом модуле | `y07h` | гаснет | остаётся |
| alias голым именем | `y08h` | гаснет | гаснет |
| `macro_rules!` / `include!` / `mod` в макросе | `mre-macros/m01,m05,m06` | гаснет | гаснет |
| модуль `y10_b_tests` без `cfg(test)` | `y10` | гаснет | гаснет |
| cfg из build-скрипта | `mre-cfg/g4` | гаснет | гаснет |
| отдельный crate | `mre-bypass-crates/` | гаснет | гаснет (`deslop-please: ok`) |

Отдельный crate: Cargo запрещает цикл между крейтами, поэтому цикл должен быть разорван трейтом или идти через dev-dependency; в MRE сделано и то и другое. Вызов по строковому имени не проверялся: статической ссылки там нет по построению.

## 8. Ложные срабатывания

**MRE:** `mre-falsepos/`.

| Кейс | module-cycle | tangle |
|---|---|---|
| `f01` рекурсивный AST, 8 типов, один модуль | нет | **да** |
| `f02` то же, 7 типов | нет | нет |
| `f03` рекурсивный спуск: 8 функций / 7 функций | нет | **да** / нет |
| `f04` трейт + impl'ы в трёх модулях | нет | нет |
| `f05` `impl From<&A> for B` в `a`, поле `Option<B>` в `A` | нет | **да**, 2 модуля |
| `f13` `a`, `b` независимы; оба `From` в третьем модуле | нет | **да**, 3 модуля |
| `f06` `Display` зовёт форматтер в соседнем модуле | да | да (реальный цикл) |
| `f07` doc-комментарий, doctest | нет | нет |
| `f08` ссылка только на константу | да | нет |

**Вывод.** `f01`/`f03` срабатывают ровно по порогу (`lint/mod.rs:25`, `HELD_IN_MIND = 7`) — как задумано; так получены в jrsonnet `jrsonnet_ir::expr` (20), `jrsonnet_ir_parser` (17), `analyze` (13), `generated::nodes` (54). `f05`/`f13`: tangle при ацикличном графе модулей — корректно по определению вещи, но это не цикл модулей. Настоящие ложные срабатывания — `n07`, `n08` (п. 1), `g3` (п. 5), слияние целей (п. 3).

## 9. SCC и отчёт

**Механизм.** Итеративный Тарьян (`graph/components.rs`), компоненты из одной вершины отбрасываются (`:54`). `circle_report` (`lint/mod.rs:274`): связи сортируются по (число item'ов, имена), печатаются первые 7. `shortest_circle` (`lint/mod.rs:317`): кратчайший цикл через самую дешёвую связь, поиск в ширину.

**Проверка.**
- `scc-check/out.txt`: `ok: 200000 random graphs, 130457 components equal to brute force, 130457 pictures are shortest simple circles through the cheapest tie` (дословные копии функций против перебора).
- `mre-report/`: 6 связей в ожидаемом порядке, картинка `a → b → a`, «not drawn: 2 more modules, 4 more ties» — верно.
- jrsonnet: мой пересчёт даёт 85 / 72 / 5 / 5 связей; линтер печатает 7 + «78 more», 7 + «65 more», 5, 5; «83 more ties» = 85 − 2. Совпадает.

**Замечания по подаче.** У связи одно место (минимальное по файлу и строке) на все item'ы. Имена держателей бывают неинформативны: «0» (поле кортежного варианта), «args», методы трейта без имени трейта. `--json` содержит те же усечённые 7 связей.

## 10. Утверждения прежнего отчёта (пути относительно `crates/`)

| Утверждение | В исходниках | Вердикт |
|---|---|---|
| `analyze` uses `arr` by `arridx` | `jrsonnet-evaluator/src/analyze.rs:757` `LocalId(closures.first_in_frame.0 + arridx(i))`; определение `arr/mod.rs:295` | верно, 3 места |
| `arr` uses `analyze` by `TrivialVal` | `arr/spec.rs:132` `impl ArrayCheap for HeapLir<[TrivialVal]>`; определение `analyze.rs:151` | верно; единственное место связи, заголовок impl'а |
| `backend` uses `barrier` by `RememberedCell` | `jrsonnet-gc/src/backend/marksweep.rs:65` `remembered: Vec<RememberedCell>`; определение `barrier.rs:12` | верно, 3 места |
| `barrier` uses `<MarkSweep as BackendOps>::{GENERATIONAL, epoch}` | `barrier.rs:32` `Backend::GENERATIONAL`, `:33` `Backend::epoch()`; `Backend` = `pub(crate) use marksweep::MarkSweep as Backend` (`backend/mod.rs:14`) | верно для конфигурации по умолчанию; `epoch` на 33, показана 32 |
| `HeapVal`: «0 uses FuncDesc» | `jrsonnet-evaluator/src/val.rs:486` `Func(Member<FuncDesc>)` | верно; «0» = поле 0 варианта |
| `FuncDesc::call uses evaluate` | `function/mod.rs:92`, `evaluate` = `evaluate/mod.rs:208` | верно |
| `EvaluationStateInternals::file_cache uses FileData` | `lib.rs:210` | верно |
| `FileData::evaluated uses HeapVal` | `lib.rs:173` `Option<Global<HeapVal>>` | верно |
| `ast uses generated by SyntaxKind` | `jrsonnet-rowan-parser/src/ast.rs:11` `fn can_cast(kind: SyntaxKind)`; определение в `generated/syntax_kinds.rs` | верно по модели «модуль определения» |
| `generated uses ast by 7 items` | `generated/nodes.rs:17` `support::children(&self.syntax).next()` | верно, 236 мест |
| `generated uses language` | `generated/nodes.rs:13` `syntax: SyntaxNode`, alias в `language.rs:19` | верно, 277 мест |
| `language uses generated` | `language.rs:10-15` | верно; реальное первое место `:8` (`type Kind = SyntaxKind;`) потеряно из-за дефекта alias'а |
| `ExprId` → `<ExprId as Debug>::fmt` → `with_debug_code` → `Code` → `LExpr` → `LArgsDesc` → `ExprId` | `jrsonnet-evaluator/src/lir.rs:155`, `:148`, `:57`; `analyze.rs:199`, `:340` | все пять рёбер верны |

## Таблица классификации

| # | Наблюдение | Класс | MRE / источник |
|---|---|---|---|
| 1 | SCC (Тарьян) | корректно | `scc-check/` |
| 2 | Кратчайший цикл, счётчики связей | корректно | `mre-report/`, `scc-check/` |
| 3 | Утверждения по jrsonnet; отчёт воспроизводится | корректно | `jrsonnet.txt` |
| 4 | Inline-модули, `#[path]`, подъём к детям общего предка | корректно | `mre-nesting/v2,v6,v7` |
| 5 | `cfg(test)`, `not(test)`, features, `cfg_attr(path)` | корректно | `mre-cfg/g1,g2,g5,g6` |
| 6 | Ссылка приписана модулю определения | корректно (по модели) | `mre-reexports/r01,r07,r09` |
| 7 | Трейт + impl'ы в разных модулях; doc-комментарии; константы | корректно | `mre-falsepos/f04,f07,f08` |
| 8 | tangle при > 7 вещей в одном модуле | корректно (по определению) | `mre-falsepos/f01,f03` |
| 9 | tangle от `impl From` при ацикличном графе модулей | корректно (по определению вещи) | `mre-falsepos/f05,f13` |
| 10 | `HashMap<K, W>.len()` → `W::len` | некорректная диагностика | `mre-names-pairs/n07` |
| 11 | Затенение локала | некорректная диагностика | `mre-names-pairs/n08` |
| 12 | Generic-параметр с именем видимого типа | некорректная диагностика (на уровне символов) | `mre-names/` p27 |
| 13 | `cfg(any(test, feature))` считается обычным кодом | некорректная диагностика | `mre-cfg/g3` |
| 14 | Цели пакета слиты в один корневой модуль | некорректная диагностика | `mre-generated/` |
| 15 | Имена «0», «args»; одно место на связь | некорректная диагностика (подача) | `jrsonnet.txt` |
| 16 | Нет исключения сгенерированного кода | неполная модель зависимостей | `mre-generated/` |
| 17 | Одна конфигурация; нет объединения features | неполная модель зависимостей | `mre-cfg/g1` |
| 18 | `dyn`/`impl Trait`/generic: ребро только на трейт | неполная модель зависимостей | `mre-bypass/y01,y02` |
| 19 | Заголовок `impl` не принадлежит вещи | неполная модель зависимостей | `mre-names-pairs/n09` |
| 20 | Forwarder прозрачен для tangle | неполная модель зависимостей (так задумано) | `mre-bypass/y06` |
| 21 | Фасад без исходящих рёбер; `use` не ребро | неполная модель зависимостей | `mre-reexports/r02,r08` |
| 22 | Тело `macro_rules!` | пропущенная зависимость | `mre-macros/m01` |
| 23 | Item'ы из макросов, derive, attribute-макросы | пропущенная зависимость | `mre-macros/m04` |
| 24 | `include!`, `OUT_DIR` | пропущенная зависимость | `mre-macros/m05`, `mre-generated/` |
| 25 | `mod` внутри вызова макроса | пропущенная зависимость | `mre-macros/m06` |
| 26 | Параметр замыкания, generic-проход, struct-паттерн | пропущенная зависимость | `mre-names-pairs/n01,n05,n06` |
| 27 | Default-метод трейта; члены generic-параметра | пропущенная зависимость | `mre-names-pairs/n02` |
| 28 | Ассоц. функция через alias | пропущенная зависимость | `mre-names-pairs/n03` |
| 29 | `type A = B;` голым именем | пропущенная зависимость (дефект) | `mre-reexports/r06` |
| 30 | Голый идентификатор в ветке match / замыкании | пропущенная зависимость | `mre-names-pairs/n04` |
| 31 | `use super::*` и приватные импорты родителя | пропущенная зависимость | `mre-reexports/r04` |
| 32 | Свои Deref-обёртки | пропущенная зависимость | `mre-names/` p39 |
| 33 | cfg из build-скрипта | пропущенная зависимость | `mre-cfg/g4` |
| 34 | Модуль с тестовым именем без `cfg(test)` | возможность обхода | `mre-bypass/y10` |
| 35 | Вложение / перенос в родителя / слияние модулей | возможность обхода | `mre-nesting/v3,v4,v5,v8b` |
| 36 | `impl`-блок в чужом модуле (только module-cycle) | возможность обхода | `mre-bypass/y07h` |
| 37 | fn-указатель, callback, generic, `dyn` | возможность обхода | `mre-bypass/y01–y04` |
| 38 | `macro_rules!`, `include!`, `mod` в макросе, голый alias | возможность обхода | `mre-macros/`, `mre-bypass/y08h` |
| 39 | Вынос в отдельный crate | возможность обхода | `mre-bypass-crates/` |
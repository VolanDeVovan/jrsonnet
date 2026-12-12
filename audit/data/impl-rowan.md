# jrsonnet-rowan-parser: слои парсера + раскладка сгенерированного кода

Ветка `audit/rowan-parser-layers`, worktree `<worktree>/rowan`, база c6e9954a. Ничего не запушено; основной репозиторий и worktree `base` не изменены (`git status` в обоих пуст).

## Коммиты
- `ab6b7f3c` refactor(rowan-parser): split parser into layered modules
  `git diff --stat c6e9954a..ab6b7f3c`: event.rs 17, grammar.rs +693 (новый), lib.rs 10, marker.rs -193 (удалён), parser.rs 889, syntax_error.rs +53 (новый); 6 файлов, +933/-922.
- `80768c00` refactor(rowan-parser): move generated syntax_kinds to a top-level module
  `git diff -M --stat ab6b7f3c..80768c00`: jsonnet.ungram 2, generated/mod.rs -1, lib.rs 4, `{generated => }/syntax_kinds.rs` 0 (чистое переименование), xtask/src/sourcegen/mod.rs 2; 5 файлов, +5/-4.

## Проверки (все через `nix develop <repo> --command`, из worktree)
- `cargo test --locked -p jrsonnet-rowan-parser -p jrsonnet-formatter -p jrsonnet-pack -p jrb -p xtask` — на базе, после коммита 1 и после коммита 2 строки `test result` совпадают: rowan-parser 51 passed, jrb 4, formatter 1, pack 0, xtask 0; 0 failed; 2 doctest ignored (как на базе).
- Снапшоты: не изменились — в `git status` нет изменённых `.snap` и нет `.snap.new`.
- `cargo clippy --locked -p jrsonnet-rowan-parser` — вывод после каждого коммита идентичен базовому (diff пуст с точностью до пути worktree). На базе и после: 1 предупреждение в lib («enum with no variants») + 4 manifest-предупреждения unused dependency + 1 у jrsonnet-ir.
- `cargo fmt --check -p jrsonnet-rowan-parser` — чисто. `cargo check --locked --workspace --all-targets` — 0 ошибок.
- Тела грамматических функций: `diff` старых строк parser.rs 283–950 и хвоста grammar.rs пуст (перенос побайтный).
- Генерация: `cargo xtask sourcegen` (алиас в .cargo/config.toml). После коммита 2 `syntax_kinds.rs` на новом месте генератор считает актуальным, в `generated/` файл заново не создаётся. `git status` чист только после `cargo xtask sourcegen` + `cargo fmt -p jrsonnet-rowan-parser` — см. «не по плану».

## Итоговые зависимости модулей
syntax_kinds ← token_set ← syntax_error ← event ← parser ← grammar; lib.rs собирает конвейер lex → Parser::new → grammar::source_file → Parser::finish → Sink → Parse. event.rs не импортирует parser, parser.rs не импортирует grammar, grammar.rs не трогает Event и поля Parser. Трейтов/dyn/generic/новых `#[allow]` не добавлено. Публичный API крейта тот же (`LocatedSyntaxError` и `SyntaxKind` реэкспортируются из новых приватных модулей под прежними именами).

## Видимость
| Элемент | Было | Стало |
|---|---|---|
| `Parser.offset/events/entered/hints/last_error_token` | pub | приватные |
| `Parser::clear_outdated_hints` | pub | приватный |
| `Marker::new` | pub | приватный |
| `Marker.start_event_idx` | pub | приватное |
| `Parser::parse` | pub | удалён → `grammar::source_file` (pub(crate)) + `Parser::finish` (pub(crate)) |
| `Parser::bump` | приватный | **pub(crate)** (расширено) |
| `Parser::bump_assert` | приватный | **pub(crate)** (расширено) |
| `Parser::current` | приватный | **pub(crate)** (расширено) |

Расширения вынужденные: грамматика вызывает `p.bump()` 45 раз, `p.bump_assert()` 10, `p.current()` 9, а раньше жила в одном модуле с Parser. `bump_remap`, `nth`, `step`, `clear_expected_syntaxes` остались приватными. Сужение `Marker::new`/`start_event_idx` в задании не требовалось явно — это следствие слияния marker.rs в parser.rs.

## Размеры (wc -l)
| Файл | До | После |
|---|---|---|
| parser.rs | 956 | 401 |
| marker.rs | 193 | — |
| event.rs | 205 | 216 |
| grammar.rs | — | 693 |
| syntax_error.rs | — | 53 |
| lib.rs | 43 | 47 |
| generated/mod.rs | 2 | 1 |
| syntax_kinds.rs | 357 (в generated/) | 357 (верхний уровень) |
| nodes.rs | 3134 | 3134 |

Файлов в src (без snapshots): 13 → 14. Итого строк 5430 → 5442.
Элементы `pub` / `pub(crate|super)` (grep по началу строки, без комментариев): база — event 3/3, marker 15/1, parser 26/3, всего 44/7 = 51; после — event 7/3, parser 23/8, grammar 0/1, syntax_error 5/0, всего 35/12 = 47.

## Что пошло не по плану
1. Генератор не воспроизводит `generated/nodes.rs` побайтно уже на базе (проверено на коммите 1, который не трогает ни nodes.rs, ни xtask): xtask вызывает голый `rustfmt` через stdin (xtask/src/sourcegen/util.rs:82), и порядок импортов выходит в старом стиле (`ast::{support, AstChildren, ...}` первой строкой). `cargo fmt` возвращает закоммиченный вид. К переносу это отношения не имеет, но требование «git status чист сразу после генерации» в буквальном виде не выполняется ни до, ни после.
2. В коммит 2 попала правка комментария в `crates/jrsonnet-rowan-parser/jsonnet.ungram:2` («generate files in src/generated» → «src/generated and src/syntax_kinds.rs») — сверх списка, но иначе комментарий стал бы неверным.
3. Других строковых привязок к путям модулей, кроме `jrsonnet_rowan_parser::generated::nodes::` в jrsonnet-formatter/src/lib.rs:198, grep по workspace не нашёл. В jrsonnet-lexer остался свой `generated/syntax_kinds.rs` — теперь раскладка двух крейтов несимметрична.

## Сомнения
- Грамматике не понадобились поля Parser, но понадобились три «сырых» метода. `bump`/`current` — это нормальный интерфейс парсера (в rust-analyzer они тоже открыты), так что это не хак, но счёт «закрыли 8, открыли 3» честнее, чем «всё стало закрытее».
- `Parse` в event.rs: формально верно (результат Sink), но файл теперь называется event, а содержит Event + Sink + Parse. Название модуля отражает содержимое хуже, чем раньше.
- parser.rs 401 строка всё ещё держит две вещи (Parser и Marker*), связанные циклом на уровне типов (`Parser::start` → Marker, `Marker::complete` → Parser). Цикл не устранён, а спрятан внутрь одного модуля — как в rust-analyzer; это осознанный компромисс, а не разрыв.
- Циклы модулей parser↔event и parser↔marker действительно исчезли, но все модули по-прежнему ходят за `SyntaxKind`, `T`, `TS` через `crate::` (реэкспорты lib.rs и `#[macro_export]`), поэтому инструмент, считающий зависимости по `use crate::X`, может по-прежнему видеть ребро «модуль → корень крейта».
- Коммит 2 даёт в основном косметику: файловые зависимости были ацикличны и до него; выигрыш только в том, что каталог `generated` перестал быть взаимозависим с ast/language. Цена — расхождение с раскладкой jrsonnet-lexer и два места вывода у генератора.

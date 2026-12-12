// Verbatim copies of deslop-please src/graph/components.rs::circles and src/lint/mod.rs::shortest_circle,
// checked against brute force on random graphs.
use std::collections::{BTreeMap, VecDeque};
pub fn circles(edges: &[Vec<usize>]) -> Vec<Vec<usize>> {
    const UNSEEN: usize = usize::MAX;
    let count = edges.len();
    let mut index = vec![UNSEEN; count];
    let mut low = vec![0; count];
    let mut on_stack = vec![false; count];
    let mut stack = Vec::new();
    let mut next = 0;
    let mut found = Vec::new();
    for start in 0..count {
        if index[start] != UNSEEN {
            continue;
        }
        let mut work = vec![(start, 0)];
        index[start] = next;
        low[start] = next;
        next += 1;
        stack.push(start);
        on_stack[start] = true;
        while let Some(&(node, edge)) = work.last() {
            if let Some(&to) = edges[node].get(edge) {
                work.last_mut().expect("the node just seen").1 += 1;
                if index[to] == UNSEEN {
                    index[to] = next;
                    low[to] = next;
                    next += 1;
                    stack.push(to);
                    on_stack[to] = true;
                    work.push((to, 0));
                } else if on_stack[to] {
                    low[node] = low[node].min(index[to]);
                }
                continue;
            }
            work.pop();
            if let Some(&(parent, _)) = work.last() {
                low[parent] = low[parent].min(low[node]);
            }
            if low[node] == index[node] {
                let mut component = Vec::new();
                while let Some(member) = stack.pop() {
                    on_stack[member] = false;
                    component.push(member);
                    if member == node {
                        break;
                    }
                }
                if component.len() > 1 {
                    component.sort_unstable();
                    found.push(component);
                }
            }
        }
    }
    found.sort();
    found
}
fn shortest_circle<T>(ties: &[((String, String), T)]) -> Vec<usize> {
    let ((start, end), _) = &ties[0];
    // By member, the tie it was first reached by, going out from `end`.
    let mut reached: BTreeMap<&str, Option<usize>> = BTreeMap::from([(end.as_str(), None)]);
    let mut queue = VecDeque::from([end.as_str()]);
    while let Some(at) = queue.pop_front().filter(|&at| at != start) {
        for (index, ((user, used), _)) in ties.iter().enumerate() {
            if user == at && !reached.contains_key(used.as_str()) {
                reached.insert(used, Some(index));
                queue.push_back(used);
            }
        }
    }
    let mut circle = vec![];
    let mut at = start.as_str();
    while let Some(&Some(index)) = reached.get(at) {
        circle.push(index);
        at = &ties[index].0.0;
    }
    circle.push(0);
    circle.reverse();
    circle
}

struct Rng(u64);
impl Rng {
    fn next(&mut self) -> u64 {
        self.0 ^= self.0 << 13;
        self.0 ^= self.0 >> 7;
        self.0 ^= self.0 << 17;
        self.0
    }
    fn below(&mut self, n: usize) -> usize { (self.next() % n as u64) as usize }
}

/// Components of two or more nodes, by transitive closure.
fn brute(edges: &[Vec<usize>]) -> Vec<Vec<usize>> {
    let n = edges.len();
    let mut reach = vec![vec![false; n]; n];
    for (a, out) in edges.iter().enumerate() { for &b in out { reach[a][b] = true; } }
    for k in 0..n { for i in 0..n { for j in 0..n { if reach[i][k] && reach[k][j] { reach[i][j] = true; } } } }
    let mut seen = vec![false; n];
    let mut found = Vec::new();
    for a in 0..n {
        if seen[a] { continue; }
        let comp: Vec<usize> = (0..n).filter(|&b| b == a || (reach[a][b] && reach[b][a])).collect();
        for &b in &comp { seen[b] = true; }
        if comp.len() > 1 { found.push(comp); }
    }
    found.sort();
    found
}

/// Length of the shortest circle through tie 0 (`start -> end`): 1 + shortest path end -> start.
fn brute_shortest(ties: &[((String, String), usize)]) -> usize {
    let ((start, end), _) = &ties[0];
    let mut dist: BTreeMap<&str, usize> = BTreeMap::from([(end.as_str(), 0)]);
    let mut queue = VecDeque::from([end.as_str()]);
    while let Some(at) = queue.pop_front() {
        for ((user, used), _) in ties {
            if user == at && !dist.contains_key(used.as_str()) {
                dist.insert(used, dist[at] + 1);
                queue.push_back(used);
            }
        }
    }
    dist[start.as_str()] + 1
}

fn main() {
    let mut rng = Rng(0x9E3779B97F4A7C15);
    let (mut graphs, mut components, mut circles_checked) = (0u32, 0u32, 0u32);
    for round in 0..200_000 {
        let n = 1 + rng.below(9);
        let density = 1 + rng.below(4);
        let mut edges = vec![Vec::new(); n];
        for a in 0..n { for b in 0..n {
            // self-loops and duplicate edges are kept: the lints pass duplicates (tangles) too
            if rng.below(6) < density { edges[a].push(b); if rng.below(5) == 0 { edges[a].push(b); } }
        } }
        let got = circles(&edges);
        let want = brute(&edges);
        assert_eq!(got, want, "round {round}: {edges:?}");
        graphs += 1;
        components += got.len() as u32;
        for comp in &got {
            // the ties of the component, as circle_report sorts them: by (cost, names)
            let mut ties: Vec<((String, String), usize)> = Vec::new();
            for &a in comp { for &b in &edges[a] {
                if a != b && comp.contains(&b) && !ties.iter().any(|((u, v), _)| *u == format!("n{a}") && *v == format!("n{b}")) {
                    ties.push(((format!("n{a}"), format!("n{b}")), 1 + rng.below(3)));
                }
            } }
            ties.sort_by(|(a, ca), (b, cb)| (ca, a).cmp(&(cb, b)));
            let circle = shortest_circle(&ties);
            // it is a circle: each tie ends where the next starts, the last ends at the first's start
            for (i, &at) in circle.iter().enumerate() {
                let next = circle[(i + 1) % circle.len()];
                assert_eq!(ties[at].0 .1, ties[next].0 .0, "not a circle: {ties:?} {circle:?}");
            }
            assert_eq!(circle[0], 0);
            let mut members: Vec<&str> = circle.iter().map(|&at| ties[at].0 .0.as_str()).collect();
            members.sort(); members.dedup();
            assert_eq!(members.len(), circle.len(), "a member twice: {ties:?} {circle:?}");
            assert_eq!(circle.len(), brute_shortest(&ties), "not shortest: {ties:?} {circle:?}");
            circles_checked += 1;
        }
    }
    println!("ok: {graphs} random graphs, {components} components equal to brute force, {circles_checked} pictures are shortest simple circles through the cheapest tie");
}

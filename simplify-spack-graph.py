#!/usr/bin/env python

# Simplify the output of "spack graph --dot".
#
# 1. gcc-runtime and glibc nodes are very busy, and rarely useful, so
#    they're removed.
# 2. Node labels are simplified, removing the hash and the compiler.
#
# This greatly improves readability of the remaining graph elements:
# when processed through "dot -Tpdf", the page size for wireshark's
# graph is reduced by 75%, and is readable when zoomed to full width
# on a 27" 2560x1440 screen.
#
# Usage: simplify-spack-graph.py < file.dot | open -f -a Preview

# Other notes on graphs
# edge colors are -- build: dodgerblue, link: crimson, run: goldenrod
# node fill colors are -- build_dependencies: coral
import re
import sys


def simplify_node_labels(l_list):
    """
    Simplify node labels by removing the short hash and the compiler spec    
    """
    label_pattern = r'(label)=\"([^/]*)/(?:[^\"]*)\"'
    label_replacement = r'\1="\2"'
    return [re.sub(label_pattern, label_replacement, l) for l in l_list]


def get_glibc_hash(l_list):
    """
    Find the glibc hash so we can remove all nodes/edges referencing it
    """
    glibc_pattern = r'"(\w*)" \[label="glibc@.*'
    for l in l_list:
        m = re.search(glibc_pattern, l)
        if m:
            hash = m.groups()[0]
            break
    return hash


def get_compiler_wrapper_hash(l_list):
    """
    Find the compiler-wrapper hash so we can remove all nodes/edges referencing it
    """
    compiler_wrapper_pattern = r'"(\w*)" \[label="compiler-wrapper@.*'
    hash = None # if we graph only with "run,link" edge types, we never see compiler-wrapper
    for l in l_list:
        m = re.search(compiler_wrapper_pattern, l)
        if m:
            hash = m.groups()[0]
            break
    return hash


def get_gcc_runtime_hashes(l_list):
    """
    Find all gcc-runtime hashes so we can remove all nodes/edges referencing them
    """
    gcc_runtime_pattern = r'"(\w*)" \[label="gcc-runtime@.*'
    hashes = []
    for l in l_list:
        m = re.search(gcc_runtime_pattern, l)
        if m:
            hashes.append(m.groups()[0])
    return hashes


def remove_unneeded_nodes(l_list, cw_hash, gl_hash, gr_hashes):
    """
    Remove compiler-wrapper, glibc, and gcc-runtime nodes and edges
    """
    updated_lines2 = []
    for l in l_list:
        hash_absent = True
        if (gl_hash not in l) and (str(cw_hash) not in l):
            for hash in gr_hashes:
                if hash in l:
                    hash_absent = False
                    break
            if hash_absent:
                updated_lines2.append(l)
    return updated_lines2


def remove_unconnected_nodes(l_list):
    """
    Remove any unconnected nodes
    """
    edge_pattern = r'(".[^"]*") -> (".[^"]*")'
    node_pattern = r'(".[^"]*") \[label=".[^"]*"\]'

    connected_nodes = []
    for l in l_list:
        m = re.search(edge_pattern, l)
        if m:
            connected_nodes += m.groups()
    connected_nodes = set(connected_nodes)
    updated_lines2 = []
    for l in l_list:
        m = re.search(node_pattern, l)
        if not m:
            updated_lines2.append(l)
        else:
            for g in m.groups():
                if g in connected_nodes:
                    updated_lines2.append(l)
    return updated_lines2


lines = sys.stdin.readlines()

lines = simplify_node_labels(lines)
glibc_hash = get_glibc_hash(lines)
compiler_wrapper_hash = get_compiler_wrapper_hash(lines)
gcc_runtime_hashes = get_gcc_runtime_hashes(lines)
lines = remove_unneeded_nodes(lines, compiler_wrapper_hash, glibc_hash, gcc_runtime_hashes)
lines = remove_unconnected_nodes(lines)

for l in lines:
    print(l.rstrip())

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
import logging
import re
import sys

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.ERROR)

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
    hash = None # if we graph only with "run" edge types, we never see glibc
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
        if (str(gl_hash) not in l) and (str(cw_hash) not in l):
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


def make_package_dicts(l_list):
    """
    Return dictionaries of:
    - package lists keyed by compiler name@version/hash
    - package names keyed by package hash
    - compilers keyed by package hash
    """
    packages_by_compiler = {}
    packages_by_hash = {}
    compilers_by_package = {}
    node_pattern = r'"([^\"]*)" \[(?:label)=\"([^/]*)/([^\%]*)%([^\"]*)\"\]'
    # Given a string
    #   "f6rpgxh5eegdhbgdza2z3a5iiichrno3" [label="nvptx-tools@2023-09-13/f6rpgxh%gcc@15.3.0/6fxhohvm6hveq6djmoc7w3cruqfyaqrr"]
    # we get groups for "f6rpgxh5eegdhbgdza2z3a5iiichrno3", "nvptx-tools@2023-09-13", "f6rpgxh", "gcc@15.3.0/6fxhohvm6hveq6djmoc7w3cruqfyaqrr"
    for line in l_list:
        m = re.search(node_pattern, line)
        if m:
            logging.debug("Found compiler-dependent node on line containing: %s", line.strip())
            package_hash, package_version, short_hash, compiler_hash = m.groups()
            if compiler_hash in packages_by_compiler:
                packages_by_compiler[compiler_hash].append(package_version)
            else:
                packages_by_compiler[compiler_hash] = [package_version]
            packages_by_hash[package_hash] = package_version
            compilers_by_package[package_hash] = compiler_hash
        else:
            logging.debug("Found no compiler-dependent node on line containing: %s", line.strip())

    return packages_by_compiler, packages_by_hash, compilers_by_package


def restyle_cross_compiler_edges(l_list, compiler_dict, package_dict, new_style='[color=red]'):
    """
    Visually identify graph edges with nodes depending on different compilers, unless the second node is gcc
    """
    edge_pattern = r'"([^"]*)" -> "([^"]*)"'
    # Given a string
    #   "pyjlnlll3f54e6wlj7mvfagqiaogyoek" -> "w2qvt655xd5iicpzswunlwloq4cdg5jj"
    # we get groups for "pyjlnlll3f54e6wlj7mvfagqiaogyoek", "w2qvt655xd5iicpzswunlwloq4cdg5jj"
    updated_lines = []
    for line in l_list:
        m = re.search(edge_pattern, line)
        if m:
            hash_1, hash_2 = m.groups()
            if (hash_1 in compiler_dict and hash_2 in compiler_dict) and (compiler_dict[hash_1] != compiler_dict[hash_2]) and 'gcc' not in package_dict[hash_2]:
                logging.debug("%s crosses compiler boundaries: %s, %s", line.strip(), compiler_dict[hash_1], compiler_dict[hash_2])
                updated_lines.append(f"{line.strip()} {new_style}\n")
            else:
                updated_lines.append(line)
        else:
            updated_lines.append(line)
    return updated_lines


lines = sys.stdin.readlines()

packages_by_compiler, packages_by_hash, compilers_by_package = make_package_dicts(lines)
# print(packages_by_compiler)
# print(packages_by_hash)
# print(compilers_by_package)

lines = simplify_node_labels(lines)
glibc_hash = get_glibc_hash(lines)
compiler_wrapper_hash = get_compiler_wrapper_hash(lines)
gcc_runtime_hashes = get_gcc_runtime_hashes(lines)
lines = remove_unneeded_nodes(lines, compiler_wrapper_hash, glibc_hash, gcc_runtime_hashes)
lines = remove_unconnected_nodes(lines)
lines = restyle_cross_compiler_edges(lines, compilers_by_package, packages_by_hash)

for l in lines:
    print(l.rstrip())

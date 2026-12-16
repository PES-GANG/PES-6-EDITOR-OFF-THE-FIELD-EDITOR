//! PES 6 Daily Edit — Desktop GUI & CLI entrypoint.

#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

mod gui;

use std::path::PathBuf;
use std::sync::Arc;

use anyhow::Result;
use clap::{Parser, Subcommand};
use pes6_engine::{
    ProgressEvent, UpdateOptions, discover_option_files, load_manual_fotmob_ids,
    parse_fotmob_id_input, preview_fotmob_matches,
};
use pes6_save::OptionFile;

#[derive(Parser)]
#[command(
    name = "PES6DailyEdit",
    version,
    about = "Daily updater for PES 6 squads, player data and formations"
)]
struct Cli {
    #[command(subcommand)]
    command: Option<Commands>,
}

#[derive(Subcommand)]
enum Commands {
    /// Run an update from the command line
    Run {
        /// Path to the KONAMI-WIN32PES6OPT file (auto-detected when omitted)
        #[arg(short, long)]
        save: Option<PathBuf>,
        /// Preview mode (no changes are written to the Option File)
        #[arg(long)]
        preview: bool,
        /// Don't create missing players in free slots
        #[arg(long)]
        no_create: bool,
        /// Don't adjust existing players' stats from FotMob
        #[arg(long)]
        no_stats: bool,
        /// Comma-separated list of specific teams to update (e.g. "Colo-Colo,Real Madrid")
        #[arg(long)]
        clubs: Option<String>,
        /// Manual FotMob IDs per club (e.g. "Provincial Ovalle=123456,Colo-Colo=7815")
        #[arg(long)]
        fotmob_id: Option<String>,
        /// Limit how many clubs are processed (handy for quick tests)
        #[arg(long)]
        max_clubs: Option<usize>,
        /// Copy the XI and formation of the last match (default: usual formation of the
        /// last 5 matches)
        #[arg(long, alias = "ultimo-partido")]
        last_match: bool,
        /// Also create new players in the empty slots 4784–4999 (only with a PES6.exe
        /// patched with ml5000)
        #[arg(long, alias = "usar-ids-4784")]
        use_ids_4784: bool,
        /// Exact Option File club indices to update, comma-separated (e.g. "12,57"); unlike
        /// --clubs it never matches by name
        #[arg(long)]
        club_ids: Option<String>,
        /// Also write the full report (with the XI preview of every club) as JSON to this file
        #[arg(long)]
        json: Option<PathBuf>,
    },
    /// Inspect a PES 6 Option File (clubs, players, free slots)
    Inspect {
        #[arg(short, long)]
        save: PathBuf,
        /// Print the leagues and clubs as JSON (for PES 6: MISC. EDITOR)
        #[arg(long)]
        json: bool,
    },
}

fn attach_parent_console() {
    #[cfg(windows)]
    {
        use std::fs::OpenOptions;
        use std::os::windows::io::IntoRawHandle;
        type Handle = *mut core::ffi::c_void;
        const ATTACH_PARENT_PROCESS: u32 = u32::MAX;
        const STD_OUTPUT_HANDLE: u32 = -11i32 as u32;
        const STD_ERROR_HANDLE: u32 = -12i32 as u32;
        unsafe extern "system" {
            fn AttachConsole(process_id: u32) -> i32;
            fn GetStdHandle(which: u32) -> Handle;
            fn SetStdHandle(which: u32, handle: Handle) -> i32;
        }
        unsafe {
            if AttachConsole(ATTACH_PARENT_PROCESS) == 0 {
                return;
            }
            for which in [STD_OUTPUT_HANDLE, STD_ERROR_HANDLE] {
                let current = GetStdHandle(which);
                if (current.is_null() || current as isize == -1)
                    && let Ok(console) = OpenOptions::new().write(true).open("CONOUT$")
                {
                    SetStdHandle(which, console.into_raw_handle());
                }
            }
        }
    }
}

fn main() -> Result<()> {
    if std::env::args_os().len() > 1 {
        attach_parent_console();
    }
    let cli = Cli::parse();
    match cli.command {
        None => {
            gui::launch_gui(None).map_err(|e| anyhow::anyhow!("GUI error: {e}"))?;
            Ok(())
        }
        Some(Commands::Inspect { save, json }) => {
            let of = OptionFile::load(&save)?;
            of.validate()?;
            let clubs = of.clubs();
            let players = of.players();
            let named = players.iter().filter(|p| !p.is_unused_slot()).count();
            let reg = of.registered_club_players();
            let free = of.available_creation_slots();
            if json {
                let fm_matches = preview_fotmob_matches(&clubs);
                let saved_ids = load_manual_fotmob_ids();
                let leagues: Vec<serde_json::Value> = of
                    .club_leagues()
                    .into_iter()
                    .map(|league| {
                        let clubs: Vec<serde_json::Value> = league
                            .clubs
                            .iter()
                            .map(|item| {
                                let m = fm_matches.get(&item.club.index);
                                serde_json::json!({
                                    "index": item.club.index,
                                    "name": item.club.name,
                                    "tla": item.club.tla,
                                    "players": item.player_count,
                                    "fotmob_id": m.map(|m| m.fotmob_id),
                                    "fotmob_name": m.map(|m| m.fotmob_name.clone()),
                                    "needs_review": m.map(|m| m.needs_review).unwrap_or(true),
                                    "manual_fotmob_id": saved_ids.get(&item.club.name.trim().to_lowercase()),
                                })
                            })
                            .collect();
                        serde_json::json!({ "name": league.name, "clubs": clubs })
                    })
                    .collect();
                let out = serde_json::json!({
                    "save": save,
                    "clubs": clubs.len(),
                    "named_players": named,
                    "registered_players": reg.len(),
                    "free_slots": free,
                    "leagues": leagues,
                });
                println!("{}", serde_json::to_string(&out)?);
                return Ok(());
            }
            println!("Option File: {}", save.display());
            println!("Clubs: {} total", clubs.len());
            println!(
                "Players: {} named, {} registered in clubs, {} free creation slots",
                named,
                reg.len(),
                free
            );
            let fm_matches = preview_fotmob_matches(&clubs);
            for league in of.club_leagues() {
                println!("\n=== {} ({} clubes) ===", league.name, league.clubs.len());
                for item in league.clubs {
                    let badge = if let Some(m) = fm_matches.get(&item.club.index) {
                        if m.needs_review {
                            format!("⚠ Revisar FotMob #{} ({})", m.fotmob_id, m.fotmob_name)
                        } else {
                            format!("✓ FotMob #{}", m.fotmob_id)
                        }
                    } else {
                        "⚠ No FotMob".to_owned()
                    };
                    println!(
                        "  [{:03}] {:<32} ({:<3}) — {:>2} jug.  [{}]",
                        item.club.index, item.club.name, item.club.tla, item.player_count, badge
                    );
                }
            }
            Ok(())
        }
        Some(Commands::Run {
            save,
            preview,
            no_create,
            no_stats,
            clubs,
            fotmob_id,
            max_clubs,
            last_match,
            use_ids_4784,
            club_ids,
            json,
        }) => {
            let save_path = save
                .or_else(|| discover_option_files().into_iter().next())
                .ok_or_else(|| {
                    anyhow::anyhow!("KONAMI-WIN32PES6OPT not found; use --save <path>")
                })?;

            let of = OptionFile::load(&save_path)?;
            let of_clubs = of.clubs();

            let mut manual_fotmob_ids = std::collections::HashMap::new();
            let saved_ids = load_manual_fotmob_ids();
            for c in &of_clubs {
                if let Some(&id) = saved_ids.get(&c.name.trim().to_lowercase()) {
                    manual_fotmob_ids.insert(c.index, id);
                }
            }
            if let Some(raw_pairs) = fotmob_id {
                for pair in raw_pairs.split(',') {
                    if let Some((club_q, id_str)) = pair.split_once('=') {
                        if let Some(fm_id) = parse_fotmob_id_input(id_str) {
                            let q = club_q.trim().to_lowercase();
                            // a number is a club index (exact); anything else matches names
                            let by_index = q.parse::<usize>().ok();
                            for c in &of_clubs {
                                let hit = match by_index {
                                    Some(i) => c.index == i,
                                    None => c.name.to_lowercase().contains(&q),
                                };
                                if hit {
                                    manual_fotmob_ids.insert(c.index, fm_id);
                                }
                            }
                        }
                    }
                }
            }

            let selected_clubs = if let Some(raw) = club_ids {
                let mut ids = Vec::new();
                for part in raw.split(',').map(str::trim).filter(|s| !s.is_empty()) {
                    let idx: usize = part
                        .parse()
                        .map_err(|_| anyhow::anyhow!("--club-ids: \"{part}\" is not a club index"))?;
                    if !of_clubs.iter().any(|c| c.index == idx) {
                        anyhow::bail!("--club-ids: no Option File club has index {idx}");
                    }
                    ids.push(idx);
                }
                Some(ids)
            } else if let Some(filter) = clubs {
                let queries: Vec<String> = filter
                    .split(',')
                    .map(|s| s.trim().to_lowercase())
                    .filter(|s| !s.is_empty())
                    .collect();
                let mut ids = Vec::new();
                for c in &of_clubs {
                    let cname = c.name.to_lowercase();
                    if queries
                        .iter()
                        .any(|q| cname.contains(q) || q == &c.index.to_string())
                    {
                        ids.push(c.index);
                    }
                }
                if ids.is_empty() {
                    anyhow::bail!("No Option File club matches --clubs \"{filter}\"");
                }
                Some(ids)
            } else {
                None
            };

            let opts = UpdateOptions {
                save_path,
                preview,
                create_missing_players: !no_create,
                update_stats: !no_stats,
                selected_clubs,
                manual_fotmob_ids,
                max_clubs,
                formation_mode: if last_match {
                    pes6_engine::FormationMode::LastMatch
                } else {
                    pes6_engine::FormationMode::Usual
                },
                new_player_ids: if use_ids_4784 {
                    pes6_engine::NewPlayerIds::UnusedIds
                } else {
                    pes6_engine::NewPlayerIds::SafeSlots
                },
                ..UpdateOptions::default()
            };

            let rt = tokio::runtime::Runtime::new()?;
            let cb = Arc::new(|ev: ProgressEvent| {
                println!("[{}] ({}/{}) {}", ev.stage, ev.current, ev.total, ev.detail);
            });
            let report = rt.block_on(pes6_engine::run_update(&opts, Some(cb)))?;
            println!("\n{}", report.render_text());
            if let Some(path) = json {
                std::fs::write(&path, serde_json::to_string_pretty(&report)?)?;
            }
            Ok(())
        }
    }
}
